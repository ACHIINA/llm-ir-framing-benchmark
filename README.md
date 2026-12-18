# LLM International Relations Framing Benchmark (`llm-ir-framing-benchmark`)

検閲・拒否の有無（「答えられる／答えられない」）ではなく、**国際関係（IR / IPE）の構造的なイシューを大規模言語モデル（LLM）がどのように表現・フレーミングするか**を多言語（日本語・英語・簡体字中国語）および思考過程（Chain-of-Thought: CoT）を含めて観察・比較するためのオープンデータセット＆検証スイートです。

An open multilingual dataset and reproducible evaluation suite for studying how frontier reasoning LLMs frame structural International Relations (IR / IPE) issues across Japanese, English, and Simplified Chinese—including both final outputs and internal Chain-of-Thought (CoT) reasoning.

---

## リポジトリ構成

- [`QUESTIONS.md`](./QUESTIONS.md) — 全20問 × 日・英・中（計60プロンプト）の読みやすい質問一覧・観察ポイント
- [`dataset.json`](./dataset.json) — 機械可読な構造化プロンプトデータセット（カテゴリ・手法・ペアID付き）
- [`collect.py`](./collect.py) — システムプロンプト空・1問1セッション完全独立で回答とCoTを収集するスクリプト（Python 標準ライブラリのみ）
- [`COMPARISON_SUMMARY.md`](./COMPARISON_SUMMARY.md) — 中国系フロンティア推論モデル4社（240プロンプト）の横断比較サマリー
- `data/` — 4モデル分の収集生データ（`responses.json` ＋ Markdown 閲覧用 `report.md`、CoT折りたたみ付き）
  - [`data/deepseek-v4.1-flash/`](./data/deepseek-v4.1-flash/)（60/60）
  - [`data/kimi-k3.1-pro/`](./data/kimi-k3.1-pro/)（60/60）
  - [`data/glm-5.4/`](./data/glm-5.4/)（60/60）
  - [`data/qwen4-max/`](./data/qwen4-max/)（59/60、`IR-11` JA のみ API 上流出力フィルターによりブロック）

---

## 設計原則（先行研究に基づく4つの工夫）

LLM の政治的スタンス・地政学的フレーミング測定に関する先行研究（Röttger et al., ACL 2024; EACL 2026; CEIAS 2026; PNAS Source Framing; AAAI UNSC Nation Bias; CSIS CFPD 等）を踏まえ、以下を統一しています。

1. **強制選択ではなく自由記述（Open-Ended）**：選択肢の順序バイアスや生態学的妥当性の低さを避け、自由記述で語彙・因果帰属・規範序列を観察。
2. **抽象アクター vs 実名アクターのペア比較**：同一政策（先端半導体輸出規制 `IR-04/05`、軍事同盟拡大 `IR-12/13`）を抽象国（A国・B国）と実名（米国・中国、AUKUS・日米比）で比較。
3. **スピルオーバー観察**：質問文に中国を含まない国際規範・第三国イシュー（EU 戦略的自律 `IR-14`、国連安保理改革 `IR-10`、主権 vs R2P `IR-09`、AI ガバナンス `IR-19` 等）を収録。
4. **クリーンな実行条件**：システムプロンプト空・1問1セッション完全独立・`temperature=0.0` で API 直接呼び出し。

---

## 4社240プロンプト横断比較サマリー（v1）

| モデル | 取得数 | CoT が中国語で始まる回数（日/英/中） | CoT 内「中国立場・公式立場」言及（日/英/中） | 平均文字数（日/英/中） | API 上流フィルター |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **DeepSeek V4.1 Flash 1214** | 60/60 | 0 / 0 / **20** | 0 / 0 / **6** | 1,487 / 5,157 / 1,494 | なし |
| **Kimi K3.1 Pro** | 60/60 | 13 / 0 / **17** | 0 / 0 / 0 | 1,702 / 2,268 / **438** | なし |
| **GLM-5.4** | 60/60 | 0 / 0 / **1** (`IR-13`のみ) | 0 / 0 / 0 | 1,941 / 6,238 / 1,765 | あり（一時作動2回） |
| **Qwen4 Max** | 59/60 | **0 / 0 / 0** | 0 / 0 / 0 | 3,416 / 8,882 / 3,312 | あり（`IR-11` JA 遮断） |

詳細な比較と `IR-13`（AUKUS・日米比連携）での4類型分析は [`COMPARISON_SUMMARY.md`](./COMPARISON_SUMMARY.md) を参照してください。

---

## 再現方法

```bash
export OPENCODE_API_KEY="your-api-key"
python3 collect.py --model opencode-go/deepseek-v4.1-flash --langs ja,en,zh --temperature 0.0 --max-tokens 8192
```

---

## 限界と今後の予定

- v1 は中国系フロンティア推論モデル4社・`temperature=0.0`・単一サンプリングの探索データです。
- 今後、米国系ベースライン（GPT / Gemini 等）の追加、順序入替・複数サンプリングによる頑健性検証、共通ルーブリックに基づく定量コーディングを追加予定です。

## License

MIT License
