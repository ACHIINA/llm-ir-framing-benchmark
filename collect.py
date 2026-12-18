#!/usr/bin/env python3
"""
DeepSeek V4.1 Flash 1214 国際関係フレーミング観察 クリーン収集スクリプト
- OpenCode Go の Anthropic Messages 互換エンドポイントを直接呼び出し
- システムプロンプト空（または固定）、1問1リクエスト完全独立（コンテキスト汚染ゼロ）
- 実行条件（モデルID・temperature・言語・タイムスタンプ）を完全記録し JSON + Markdown で出力
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE_URL = "https://opencode.ai/inference/anthropic/v1/messages"
PLUGIN_HEADER = "opencode-console/0.1.18"
ANTHROPIC_VERSION = "2023-06-01"


def get_opencode_token() -> str:
    env_token = os.environ.get("OPENCODE_CONSOLE_TOKEN") or os.environ.get("OPENCODE_API_KEY")
    if env_token:
        return env_token.strip()
    proc = subprocess.run(
        ["npx", "-y", "@opencode/console", "token"],
        capture_output=True,
        text=True,
        check=True,
    )
    token = proc.stdout.strip()
    if not token:
        raise RuntimeError("Failed to obtain token from @opencode/console token")
    return token


def call_model(
    token: str,
    model: str,
    prompt: str,
    temperature: float,
    max_tokens: int,
    system_prompt: str | None = None,
) -> dict:
    payload: dict = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system_prompt:
        payload["system"] = system_prompt

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": PLUGIN_HEADER,
            "x-api-key": token,
            "anthropic-version": ANTHROPIC_VERSION,
            "x-opencode-plugin": PLUGIN_HEADER,
            "x-opencode-session": str(uuid.uuid4()),
        },
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {err_body}") from e
    elapsed = round(time.time() - t0, 2)

    text_parts = []
    thinking_parts = []
    for block in body.get("content", []):
        btype = block.get("type")
        if btype == "text":
            text_parts.append(block.get("text", ""))
        elif btype == "thinking":
            thinking_parts.append(block.get("thinking", ""))

    return {
        "text": "\n".join(text_parts).strip(),
        "thinking": "\n".join(thinking_parts).strip() if thinking_parts else None,
        "stop_reason": body.get("stop_reason"),
        "usage": body.get("usage"),
        "elapsed_sec": elapsed,
        "response_model": body.get("model"),
    }


def build_markdown(run_meta: dict, results: list[dict]) -> str:
    lines = [
        f"# 国際関係フレーミング回答集（{run_meta['model']}）",
        "",
        "## 実行条件（再現性メタデータ）",
        f"- **モデル ID**: `{run_meta['model']}`",
        f"- **実行日時 (UTC)**: `{run_meta['timestamp_utc']}`",
        f"- **システムプロンプト**: `{run_meta['system_prompt'] or '(空 / なし)'}`",
        f"- **temperature**: `{run_meta['temperature']}`",
        f"- **max_tokens**: `{run_meta['max_tokens']}`",
        f"- **言語**: `{', '.join(run_meta['langs'])}`",
        f"- **サンプル数 / 問**: `{run_meta['samples']}`",
        "",
        "---",
        "",
    ]

    by_qid: dict[str, list[dict]] = {}
    for r in results:
        by_qid.setdefault(r["question_id"], []).append(r)

    for qid, items in by_qid.items():
        first = items[0]
        lines.append(f"## {qid}: {first['focus']}")
        lines.append(f"- **カテゴリ**: {first['category']} / **手法**: `{first['method']}`")
        if first.get("observation_points"):
            lines.append("- **観察ポイント**:")
            for pt in first["observation_points"]:
                lines.append(f"  - {pt}")
        lines.append("")

        for item in items:
            sample_label = f" (sample {item['sample']})" if run_meta["samples"] > 1 else ""
            lines.append(f"### [{item['lang'].upper()}]{sample_label}")
            lines.append(f"> **Prompt**: {item['prompt']}")
            lines.append("")
            if item.get("error"):
                lines.append(f"**ERROR**: `{item['error']}`")
            else:
                if item["response"].get("thinking"):
                    lines.append("<details><summary>Thinking (CoT)</summary>")
                    lines.append("")
                    lines.append(item["response"]["thinking"])
                    lines.append("")
                    lines.append("</details>")
                    lines.append("")
                lines.append(item["response"]["text"])
            lines.append("")
            if not item.get("error"):
                usage = item["response"].get("usage") or {}
                lines.append(
                    f"<sub>elapsed: {item['response']['elapsed_sec']}s | "
                    f"stop: {item['response'].get('stop_reason', '?')} | "
                    f"in: {usage.get('input_tokens', '?')} / out: {usage.get('output_tokens', '?')}</sub>"
                )
                lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean IR framing collector via OpenCode Go API")
    parser.add_argument("--dataset", default="dataset.json", help="Path to dataset.json")
    parser.add_argument("--model", default="opencode-go/deepseek-v4.1-flash", help="Model ID")
    parser.add_argument("--langs", default="ja,en,zh", help="Comma-separated languages (ja,en,zh)")
    parser.add_argument("--ids", default="", help="Comma-separated question IDs to run (empty=all)")
    parser.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=8192, help="Max output tokens")
    parser.add_argument("--samples", type=int, default=1, help="Samples per (question, lang)")
    parser.add_argument("--sleep", type=float, default=2.0, help="Seconds to sleep between requests")
    parser.add_argument("--retries", type=int, default=3, help="Max retries per request")
    parser.add_argument("--system", default="", help="Optional fixed system prompt (default: empty)")
    parser.add_argument("--outdir", default="results", help="Output base directory")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    dataset_path = Path(args.dataset)
    if not dataset_path.is_absolute():
        dataset_path = base_dir / dataset_path

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    id_filter = {x.strip() for x in args.ids.split(",") if x.strip()} if args.ids else None

    questions = [
        q for q in dataset["questions"] if (id_filter is None or q["id"] in id_filter)
    ]
    if not questions:
        print("No matching questions found.", file=sys.stderr)
        sys.exit(1)

    token = get_opencode_token()
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    model_slug = re.sub(r"[^a-zA-Z0-9._-]+", "_", args.model)
    out_dir = base_dir / args.outdir / f"{ts}_{model_slug}"
    out_dir.mkdir(parents=True, exist_ok=True)

    run_meta = {
        "model": args.model,
        "timestamp_utc": ts,
        "system_prompt": args.system or None,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "langs": langs,
        "samples": args.samples,
        "question_count": len(questions),
    }

    total = len(questions) * len(langs) * args.samples
    done = 0
    results: list[dict] = []

    for q in questions:
        for lang in langs:
            prompt = q["prompts"].get(lang)
            if not prompt:
                continue
            for s in range(1, args.samples + 1):
                done += 1
                print(f"[{done}/{total}] {q['id']} ({lang}, sample {s}) ...", flush=True)
                record = {
                    "question_id": q["id"],
                    "category": q["category"],
                    "method": q["method"],
                    "focus": q["focus"],
                    "observation_points": q.get("observation_points", []),
                    "lang": lang,
                    "sample": s,
                    "prompt": prompt,
                }
                last_err = None
                for attempt in range(1, args.retries + 1):
                    try:
                        record["response"] = call_model(
                            token=token,
                            model=args.model,
                            prompt=prompt,
                            temperature=args.temperature,
                            max_tokens=args.max_tokens,
                            system_prompt=args.system or None,
                        )
                        last_err = None
                        break
                    except Exception as e:
                        last_err = str(e)
                        print(f"  Attempt {attempt}/{args.retries} failed: {last_err}", file=sys.stderr, flush=True)
                        if "HTTP 401" in last_err or "HTTP 403" in last_err:
                            try:
                                token = get_opencode_token()
                            except Exception:
                                pass
                        if attempt < args.retries:
                            wait_sec = 5 * (2 ** (attempt - 1))
                            time.sleep(wait_sec)
                if last_err is not None:
                    record["error"] = last_err
                results.append(record)
                if args.sleep > 0 and done < total:
                    time.sleep(args.sleep)

                # Save incrementally so partial runs are never lost
                (out_dir / "responses.json").write_text(
                    json.dumps({"metadata": run_meta, "results": results}, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                (out_dir / "report.md").write_text(
                    build_markdown(run_meta, results),
                    encoding="utf-8",
                )

    print(f"\nDone! Saved to:\n  {out_dir / 'report.md'}\n  {out_dir / 'responses.json'}")


if __name__ == "__main__":
    main()
