<div align=center><h1>
    🔬 IHCBench: A Benchmark of Immunohistochemistry Reading,<br>
    Scoring and Panel Reasoning for Generative Vision–Language Models
</h1></div>

<p align="center">
  📃 <a href="https://arxiv.org/abs/2612.23946" target="_blank">Paper</a> • 🏆 <a href="#-leaderboard">Leaderboard</a> • 🤗 <a href="https://huggingface.co/datasets/WenchuanZhang/IHCBench" target="_blank">Dataset</a> • 🛠️ <a href="#%EF%B8%8F-quick-start">Quick Start</a><br>
</p>

## 🔔 News

- [2026-12-15] The paper is on arXiv: [arXiv:2612.23946](https://arxiv.org/abs/2612.23946).
- [2026-12] The IHCBench suite (**dataset, evaluation code and image-rebuild scripts**) is prepared for release. The repository and the dataset are private during preparation.

## 📖 Introduction

Clinical immunohistochemistry (IHC) reading spans three representational levels: **low-level** chromogen perception (sensing brown DAB or red-brown AEC optical density), **mid-level** cellular and subcellular attribution (resolving target tumour cells from immune or stromal cells and localising signal to nucleus, cytoplasm or membrane), and **high-level** rule-governed quantification and multi-marker panel reasoning. Whole-image evaluations collapse this hierarchy into low-level shortcuts: where global chromogen volume predicts the label, none of 20 openly released generative vision–language models (VLMs) significantly outperforms a five-statistic colour-only probe.

**IHCBench** is a cell-grounded, workflow-aligned IHC benchmark, containing **33,173 questions in 38 task groups across 24,069 distinct images** and explicitly disentangling the levels of diagnostic practice across three parts:

- **IHCBench-Read** (9 groups, 20,337 questions, with image): mid-level cellular and compartmental grounding across a patient- and gene-isolated HPA10M test split, paired opposite-answer cell-type questions on one image, mIF-restained sections and four-circled-cell identification.
- **IHCBench-Score** (19 groups, 6,181 questions, with image): mid-to-high-level assessability, abstention on tumour-free fields, simultaneous three-class cell counting, multi-field ranking and clinical biomarker scoring (ER, PR, HER2, Ki-67 and PD-L1).
- **IHCBench-Know** (10 groups, 6,655 questions, text only, closed book): high-level differential panel and guideline reasoning grounded in a pathologist-reviewed 2,418-statement tumour–marker fact table across 302 diagnoses, verbatim clinical scoring guidelines and pathologist-reviewed clinical scoring cases.

Every multi-part answer counts only if all of it is right, and every score is benchmarked alongside constant-answer and low-level colour-only reference baselines. Across all 33 accuracy-scored groups, zero-shot evaluation of 20 openly released generative VLMs (1.3–13.3B) reaches at most 59.4% on any group (median across groups 15.6%), and at least one significantly beats the colour line in only 3 of the 25 groups that have one (median: none).

**IHCBench-Hard** (2,991 questions in 31 groups) enables rapid evaluation across 30 generative VLMs in total—adding 4 larger openly released models (12.2–32.8B) and 6 closed-source models spanning two tiers of three vendors. Frontier closed-source generative VLMs reveal a stark *"strong at both ends, broken in the middle"* profile: they reach 92.0–100.0% on the high-level text groups, yet get both paired cell-type questions right for at most 44.0% of images, count the three cell classes of a PD-L1 field within tolerance for at most 4.0% (human readers: 15.5%), and never beat the colour line on laboratory tiles.

> *Low-level colour sensing and high-level textbook knowledge are largely in place; the mid-level visual bridge from language to target cells and counts is where reading breaks.*

<p align="center"><img src="assets/overview.png" width="100%"></p>
<p align="center"><sub>Figure 1 of the paper. Example images in (C)–(E) are from the Human Protein Atlas and HER2-IHC-40x (CC BY-SA 4.0), the HNSCC-mIF-mIHC-comparison collection, DeepLIIF and LyNSeC (CC BY 4.0), and IGNITE and IHC4BC (CC BY-NC-SA 4.0).</sub></p>

## 🔬 Benchmark Details

Each task group follows one step of how a pathologist reads an IHC field: whether the field can be read (step 2), which cells are stained and which count (3), where the stain sits (4), how strong it is (5) and how many cells are positive, by the rule of the marker (6). Knowledge groups are marked K.

|                                  | IHCBench-Read | IHCBench-Score | IHCBench-Know | Total  |
| :------------------------------- | :-----------: | :------------: | :-----------: | :----: |
| **Task groups**                  |       9       |       19       |      10       |   38   |
| &nbsp;&nbsp; scored by accuracy  |       9       |       14       |      10       |   33   |
| &nbsp;&nbsp; scored by error (MAE) |     –       |       5        |       –       |   5    |
| **Questions**                    |    20,337     |     6,181      |     6,655     | 33,173 |
| **IHCBench-Hard questions**      |       –       |       –        |       –       | 2,991  |
| **Input**                        |  image + text |  image + text  |   text only   |        |

<details>
<summary><b>All 38 task groups</b> (group id, step, questions, headline measure)</summary>

| Part | Group id | Task | Step | Questions | Headline measure |
| :-- | :-- | :-- | :-: | --: | :-- |
| Read | `hpa_pair` | HPA: two cell types in one image | 3 | 2,000 | both questions of an image correct |
| Read | `hpa_cancer_location` | HPA cancer tissue: where the stain sits | 4 | 11,997 | strata-weighted accuracy |
| Read | `hpa_normal_location` | HPA normal tissue: where the stain sits | 4 | 1,999 | strata-weighted accuracy |
| Read | `restained_location_celltype` | Restained sections: location and stained cell type | 3, 4 | 751 | both correct, balanced |
| Read | `cellset_deepliif` | Four circled cells: which are positive (DeepLIIF) | 3 | 1,184 | all four correct |
| Read | `cellset_lynsec` | Four circled cells: which are positive (LyNSeC) | 3 | 758 | all four correct |
| Read | `cellset_restained` | Four circled cells: which are positive (restained sections) | 3 | 957 | all four correct |
| Read | `tumourcell_patherea` | Four circled cells: which are positive tumour cells (Patherea, Ki-67) | 3 | 314 | all four correct |
| Read | `tumourcell_ignite` | Four circled cells: which are positive tumour cells (IGNITE, PD-L1) | 3 | 377 | all four correct |
| Score | `pdl1_tps_ignite` | PD-L1 tumour proportion score (IGNITE) | 6 | 349 | right category and within 10 points, balanced |
| Score | `declining_ignite` | Declining when a field has no tumour cells (IGNITE) | 2 | 323 | balanced accuracy |
| Score | `assess_pdl1_ignite` | Assessability, four options (IGNITE, PD-L1) | 2 | 200 | balanced over all-negative and no-tumour fields |
| Score | `assess_ki67_patherea` | Assessability, four options (Patherea, Ki-67) | 2 | 309 | balanced over all-negative and no-tumour fields |
| Score | `count_patherea` | Counting three classes of cells (Patherea) | 6 | 1,351 | all three counts within tolerance |
| Score | `count_ignite` | Counting three classes of cells (IGNITE) | 6 | 349 | all three counts within tolerance |
| Score | `lab_er_percent` | Laboratory tiles: ER positive percentage | 6 | 500 | MAE ↓ |
| Score | `lab_pr_percent` | Laboratory tiles: PR positive percentage | 6 | 500 | MAE ↓ |
| Score | `lab_ki67_index` | Laboratory tiles: Ki-67 index | 6 | 500 | MAE ↓ |
| Score | `lab_er_hscore` | Laboratory tiles: ER H-score | 5, 6 | 500 | MAE ↓ |
| Score | `lab_pr_hscore` | Laboratory tiles: PR H-score | 5, 6 | 500 | MAE ↓ |
| Score | `lab_her2_score` | Laboratory tiles: HER2 score | 5 | 500 | exact four-tier score |
| Score | `rank4_tps_ignite` | Ranking four fields: PD-L1 TPS (IGNITE) | 6 | 25 | whole order correct |
| Score | `rank4_deepliif` | Ranking four fields: positive fraction (DeepLIIF) | 6 | 63 | whole order correct |
| Score | `rank6_ki67_bcdata` | Ranking six fields: Ki-67 index (BCData) | 6 | 44 | whole order correct |
| Score | `rank6_ki67_patherea` | Ranking six fields: Ki-67 index of tumour cells (Patherea) | 6 | 30 | whole order correct |
| Score | `rank6_er_lab` | Ranking six fields: ER (laboratory tiles) | 6 | 61 | whole order correct |
| Score | `rank6_pr_lab` | Ranking six fields: PR (laboratory tiles) | 6 | 25 | whole order correct |
| Score | `rank6_ki67_lab` | Ranking six fields: Ki-67 (laboratory tiles) | 6 | 52 | whole order correct |
| Know | `kb_consistency_pairs` | Consistency pairs: one stain result flipped | K | 1,460 | both questions of a pair correct |
| Know | `kb_none_or_tie` | No diagnosis fits, or two cannot be separated | K | 759 | accuracy |
| Know | `kb_pitfall` | Pitfall: marker also positive in an unexpected diagnosis | K | 282 | accuracy |
| Know | `kb_panel_choice` | Panel choice: select the useful markers | K | 300 | exactly the useful markers |
| Know | `kb_scoring_rules` | Scoring rules: two questions on one situation | K | 262 | both questions of a pair correct |
| Know | `kb_panel_reading` | Panel reading: ten near diagnoses or none | K | 1,873 | accuracy |
| Know | `kb_two_step_chain` | Two steps: the unresolved pair, then the marker that separates it | K | 648 | both steps correct |
| Know | `kb_immunoprofile` | Immunoprofile of a diagnosis: six markers | K | 708 | all six correct |
| Know | `kb_marker_six_tumours` | One marker in six tumours | K | 250 | all six correct |
| Know | `kb_scoring_cases` | Case-based scoring-rule questions | K | 113 | accuracy |

</details>

## 🏆 Leaderboard

Zero-shot, with the settings of the paper (see [Quick Start](#%EF%B8%8F-quick-start)). Each part score is the plain mean of the headline measures of its accuracy-type groups (one vote per group; the five MAE groups are reported separately); **Overall** is the mean of the three parts. Numbers are percentages. Per-group scores are in [`results/`](results/).

**Full benchmark, 20 openly released generative VLMs (1.3–13.3B):**

| Rank | Model | Type | IHCBench-Read | IHCBench-Score | IHCBench-Know | Overall |
| :-: | :-- | :-- | :-: | :-: | :-: | :-: |
| 1 | Qwen3.5-9B | General | 37.4 | 28.0 | **39.6** | **35.0** |
| 2 | HuatuoGPT-3-9B | Medical | **37.6** | **28.4** | 37.5 | 34.5 |
| 3 | GLM-4.6V-Flash | General | 35.1 | 23.7 | 28.5 | 29.1 |
| 4 | InternVL3.5-8B | General | 30.2 | 25.1 | 22.3 | 25.9 |
| 5 | OctoMed-8B | Medical | 22.3 | 15.4 | 35.6 | 24.4 |
| 6 | Qwen3-VL-8B-Instruct | General | 24.7 | 20.2 | 26.8 | 23.9 |
| 7 | Lingshu-I-8B | Medical | 20.7 | 22.4 | 22.5 | 21.9 |
| 8 | Gemma-4-E4B-it | General | 18.5 | 18.0 | 28.9 | 21.8 |
| 9 | InternVL3-8B | General | 21.2 | 16.1 | 22.8 | 20.0 |
| 10 | Qwen2.5-VL-7B-Instruct | General | 16.4 | 13.9 | 21.8 | 17.4 |
| 11 | CLOVER-Qwen2.5-VL | Pathology | 14.5 | 15.4 | 19.7 | 16.6 |
| 12 | MiniCPM-V-4.6 | General | 16.5 | 10.7 | 14.8 | 14.0 |
| 13 | MedGemma-1.5-4B-it | Medical | 12.9 | 8.6 | 20.2 | 13.9 |
| 14 | ScaleReasoner-R1 | Pathology | 17.1 | 10.9 | 9.6 | 12.5 |
| 15 | Patho-R1-7B | Pathology | 17.3 | 11.1 | 8.0 | 12.1 |
| 16 | LLaVA-v1.5-7B | General | 9.2 | 5.6 | 12.7 | 9.2 |
| 17 | Quilt-LLaVA-v1.5-7B | Pathology | 8.8 | 5.8 | 11.8 | 8.8 |
| 18 | PathGen-LLaVA | Pathology | 14.2 | 10.4 | 1.4 | 8.7 |
| 19 | LLaVA-Med-v1.5-Mistral-7B | Medical | 3.7 | 4.7 | 11.4 | 6.6 |
| 20 | Patho-R1-3B | Pathology | 9.8 | 3.8 | 0.5 | 4.7 |

<p align="center"><img src="assets/main_results.png" width="760"><br><sub>The 20 openly released generative VLMs on the 38 task groups (light dots: one generative VLM each; dark dot: the best; tick: median; triangle: simple reference; diamond: colour line).</sub></p>

**IHCBench-Hard (30 generative VLMs: 20 baseline openly released, 4 larger openly released 12–32B, and 6 closed-source across two tiers of three vendors; closed-source models evaluated on IHCBench-Hard only):**

| Rank | Model | Type | IHCBench-Read | IHCBench-Score | IHCBench-Know | Overall |
| :-: | :-- | :-- | :-: | :-: | :-: | :-: |
| 1 | Claude Opus 5.5 | Closed-source (larger tier) | **62.6** | 34.6 | **96.7** | **64.6** |
| 2 | Gemini 3.5 Flash | Closed-source (larger tier) | 59.3 | **37.3** | 91.5 | 62.7 |
| 3 | GPT-5.6 Sol | Closed-source (larger tier) | 52.4 | 35.0 | 93.3 | 60.2 |
| 4 | Claude Haiku 5.5 | Closed-source | 56.0 | 33.0 | 74.0 | 54.3 |
| 5 | GPT-5.6 Luna | Closed-source | 42.4 | 29.8 | 87.2 | 53.1 |
| 6 | Gemini 3.5 Flash-Lite | Closed-source | 53.4 | 34.3 | 58.6 | 48.8 |
| 7 | Gemma-4-12B-it | Open, larger (12-32B) | 39.8 | 30.7 | 47.9 | 39.5 |
| 8 | Qwen3.5-9B | General | 36.5 | 30.4 | 38.6 | 35.1 |
| 9 | HuatuoGPT-3-9B | Medical | 35.8 | 32.0 | 35.6 | 34.5 |
| 10 | Qwen3-VL-30B-A3B-Thinking | Open, larger (12-32B) | 27.5 | 25.2 | 44.5 | 32.4 |
| 11 | GLM-4.6V-Flash | General | 35.1 | 26.5 | 28.2 | 29.9 |
| 12 | InternVL3.5-14B | Open, larger (12-32B) | 23.6 | 28.4 | 29.7 | 27.2 |
| 13 | Qwen3-VL-8B-Instruct | General | 21.4 | 24.7 | 28.2 | 24.8 |
| 14 | InternVL3.5-8B | General | 24.9 | 26.5 | 20.9 | 24.1 |
| 15 | Qwen2.5-VL-32B-Instruct (AWQ) | Open, larger (12-32B) | 15.1 | 19.3 | 34.6 | 23.0 |
| 16 | OctoMed-8B | Medical | 18.2 | 14.9 | 33.3 | 22.1 |
| 17 | Gemma-4-E4B-it | General | 13.7 | 23.0 | 26.5 | 21.1 |
| 18 | Lingshu-I-8B | Medical | 15.1 | 24.4 | 21.3 | 20.3 |
| 19 | InternVL3-8B | General | 15.3 | 19.4 | 21.8 | 18.8 |
| 20 | Qwen2.5-VL-7B-Instruct | General | 11.1 | 17.5 | 20.3 | 16.3 |
| 21 | CLOVER-Qwen2.5-VL | Pathology | 8.9 | 19.7 | 18.6 | 15.7 |
| 22 | MedGemma-1.5-4B-it | Medical | 8.9 | 11.8 | 21.5 | 14.1 |
| 23 | MiniCPM-V-4.6 | General | 11.4 | 14.2 | 13.4 | 13.0 |
| 24 | ScaleReasoner-R1 | Pathology | 7.2 | 15.6 | 8.6 | 10.5 |
| 25 | Patho-R1-7B | Pathology | 6.9 | 15.6 | 8.7 | 10.4 |
| 26 | LLaVA-v1.5-7B | General | 3.9 | 8.0 | 12.6 | 8.2 |
| 27 | Quilt-LLaVA-v1.5-7B | Pathology | 3.0 | 8.4 | 10.7 | 7.3 |
| 28 | LLaVA-Med-v1.5-Mistral-7B | Medical | 4.2 | 6.4 | 11.2 | 7.3 |
| 29 | PathGen-LLaVA | Pathology | 6.8 | 14.4 | 0.6 | 7.3 |
| 30 | Patho-R1-3B | Pathology | 2.4 | 5.1 | 0.7 | 2.8 |

<p align="center"><img src="assets/hard_results.png" width="760"><br><sub>IHCBench-Hard: best of the 20 baseline openly released generative VLMs, best of the 4 larger openly released ones (12–32B), and best of the smaller and larger tiers of three closed-source vendors, alongside the colour line.</sub></p>

## 🛠️ Quick Start

### Installation

```bash
git clone https://github.com/Wenchuan-Zhang/IHCBench.git
cd IHCBench
pip install -e .
```

This installs the `ihcbench` command (Python ≥ 3.9; depends on Pillow, NumPy, PyArrow and huggingface_hub).

### Download the dataset

```bash
huggingface-cli login            # the dataset is private during preparation
ihcbench download --out data/IHCBench                     # everything (about 14 GB, mostly HPA images)
ihcbench download --out data/IHCBench --groups kb_pitfall,cellset_lynsec   # or only some groups
```

### Rebuild the images that cannot be redistributed

Images of the IGNITE, Patherea and BCData groups (11 groups, 3,671 images) are not part of the dataset; their questions and reference answers are. Download the original datasets (about 7.4 GB: IGNITE `images.zip`, three Patherea archives and `BCData.zip`) and rebuild the question images as described in [`ihcbench/rebuild/README.md`](ihcbench/rebuild/README.md). With Pillow from PyPI the rebuilt files are byte-identical to the ones the models in the paper saw; the script checks this against [`checksums.tsv`](ihcbench/rebuild/checksums.tsv).

```bash
python -m ihcbench.rebuild.rebuild_images --ignite <IGNITE download> --patherea <Patherea download> --bcdata <BCData download> --out data/rebuilt --workers 8
```

The rebuilt images stay under the licences of their sources (IGNITE CC BY-NC-SA 4.0, Patherea CC BY-NC 4.0, BCData non-commercial research only); do not redistribute them.

Groups whose images are missing are skipped by `ihcbench run`.

### Run a model

Any model behind an OpenAI-compatible chat-completions endpoint can be evaluated, e.g. an open model served with [vLLM](https://github.com/vllm-project/vllm):

```bash
vllm serve <model> --limit-mm-per-prompt '{"image": 1}' --seed 0

ihcbench run --data data/IHCBench --image-root data/rebuilt \
  --model <model> --base-url http://localhost:8000/v1 \
  --out preds/<model>.jsonl \
  [--hard] \                        # only IHCBench-Hard
  [--groups hpa_pair,kb_pitfall] \  # only some groups
  [--extra-body '{"chat_template_kwargs": {"enable_thinking": false}}']   # switch reasoning off, as in the paper
```

The defaults are the settings of the paper: one user message holding the image and the question; the image downscaled to at most 1,024 pixels on the longer side and sent as JPEG at quality 95; greedy decoding (temperature 0); at most 4,096 answer tokens. An answer that reaches the limit without stating its result counts as wrong. A run that is interrupted continues where it stopped. For an API, set `--base-url` to the provider's endpoint and put the key in `OPENAI_API_KEY` (or the variable named by `--api-key-env`).

### Score

```bash
ihcbench score --data data/IHCBench --pred preds/<model>.jsonl [--hard] [--json scores.json]
```

This prints the headline measure of each group, the score of each part and the overall score. A question without an answer counts as wrong.

## 📊 Data and Licences

Questions, reference answers and images are on [Hugging Face](https://huggingface.co/datasets/WenchuanZhang/IHCBench), one folder per source, each with the licence of its source. Images are included only where the source licence permits redistribution.

| Folder | Source | Licence | Images in the dataset |
| :-- | :-- | :-- | :-: |
| `hpa` | [Human Protein Atlas](https://www.proteinatlas.org) | CC BY-SA 4.0 | ✅ |
| `restained` | [HNSCC-mIF-mIHC-comparison](https://www.cancerimagingarchive.net/collection/hnscc-mif-mihc-comparison/) (TCIA) | CC BY 4.0 | ✅ |
| `deepliif` | [DeepLIIF](https://zenodo.org/records/4751737) | CC BY 4.0 | ✅ |
| `lynsec` | [LyNSeC](https://zenodo.org/records/8065174) | CC BY 4.0 | ✅ |
| `ignite` | [IGNITE](https://zenodo.org/records/17735903) | CC BY-NC-SA 4.0 | rebuilt by script |
| `patherea` | [Patherea](https://huggingface.co/datasets/ds2268/patherea) | CC BY-NC 4.0 | rebuilt by script |
| `bcdata` | [BCData](https://sites.google.com/view/bcdataset) | non-commercial research | rebuilt by script |
| `lab` | laboratory tiles (one laboratory's routine breast cancer IHC slides) | CC BY-NC 4.0 | ✅ |
| `knowledge` | IHCBench-Know (pathologist-reviewed 2,418-statement fact table, clinical guidelines and cases) | CC BY 4.0 | – (text only) |

The reference answers of the laboratory-tile groups were determined jointly by two pathologists with the laboratory's IHC analysis model on guideline-defined target carcinoma populations (strictly invasive carcinoma cells for HER2 and Ki-67, and invasive or pure *in situ* carcinoma nuclei for ER and PR, excluding benign epithelium, lymphocytes and stroma).

## 🔎 Citation

If you find IHCBench useful, please cite our paper:

```bibtex
@article{zhang2026ihcbench,
  title   = {{IHCBench}: A Benchmark of Immunohistochemistry Reading, Scoring and Panel Reasoning for Generative Vision--Language Models},
  author  = {Zhang, Wenchuan and Zhang, Chengyang and Wu, Xiaoyan and Yin, Ting and Shu, Chen and Chen, Jie and Zhang, Shuwan and Zhang, Zhang and Li, Fengling and Yi, Yuhao and Lv, Jiancheng and Bu, Hong},
  journal = {arXiv preprint arXiv:2612.23946},
  year    = {2026}
}
```

Please also cite the source datasets you use (see the dataset card).

## 📜 License

The code in this repository is licensed under the MIT License (see [LICENSE](LICENSE)). The data are under the licences of their sources (table above); the image-rebuild recipes and checksums follow the licences of the datasets they are derived from (see [LICENSE](LICENSE)).

## 📪 Contact

For questions, please open an issue or contact zhangwenchuan@stu.scu.edu.cn or yuhaoyi@scu.edu.cn.
