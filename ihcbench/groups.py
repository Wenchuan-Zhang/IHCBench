"""The 38 task groups of IHCBench (main table of the paper).

Each entry: group id, part, step of a reading (2-6; K = knowledge), source folder on Hugging Face, source dataset,
whether images are distributed with the dataset, English name, headline measure, and whether lower is better.
Images of groups with images=False are rebuilt from the original downloads (ihcbench/rebuild).
"""
from collections import namedtuple

Group = namedtuple("Group", "id part step folder source images name metric lower")

GROUPS = [
    Group('hpa_pair', 'Read', '3', 'hpa', 'Human Protein Atlas', True, 'HPA: two cell types in one image', 'both questions of an image correct', False),
    Group('hpa_cancer_location', 'Read', '4', 'hpa', 'Human Protein Atlas', True, 'HPA cancer tissue: where the stain sits', 'strata-weighted accuracy', False),
    Group('hpa_normal_location', 'Read', '4', 'hpa', 'Human Protein Atlas', True, 'HPA normal tissue: where the stain sits', 'strata-weighted accuracy', False),
    Group('restained_location_celltype', 'Read', '3, 4', 'restained', 'HNSCC-mIF-mIHC-comparison (TCIA)', True, 'Restained sections: location and stained cell type', 'both correct, balanced over answer classes', False),
    Group('cellset_deepliif', 'Read', '3', 'deepliif', 'DeepLIIF', True, 'Four circled cells: which are positive (DeepLIIF)', 'all four correct', False),
    Group('cellset_lynsec', 'Read', '3', 'lynsec', 'LyNSeC', True, 'Four circled cells: which are positive (LyNSeC)', 'all four correct', False),
    Group('cellset_restained', 'Read', '3', 'restained', 'HNSCC-mIF-mIHC-comparison (TCIA)', True, 'Four circled cells: which are positive (restained sections)', 'all four correct', False),
    Group('tumourcell_patherea', 'Read', '3', 'patherea', 'Patherea', False, 'Four circled cells: which are positive tumour cells (Patherea, Ki-67)', 'all four correct', False),
    Group('tumourcell_ignite', 'Read', '3', 'ignite', 'IGNITE', False, 'Four circled cells: which are positive tumour cells (IGNITE, PD-L1)', 'all four correct', False),
    Group('pdl1_tps_ignite', 'Score', '6', 'ignite', 'IGNITE', False, 'PD-L1 tumour proportion score (IGNITE)', 'right category and within 10 points, balanced over categories', False),
    Group('declining_ignite', 'Score', '2', 'ignite', 'IGNITE', False, 'Declining when a field has no tumour cells (IGNITE)', 'balanced accuracy', False),
    Group('assess_pdl1_ignite', 'Score', '2', 'ignite', 'IGNITE', False, 'Assessability, four options (IGNITE, PD-L1)', 'balanced accuracy over all-negative and no-tumour fields', False),
    Group('assess_ki67_patherea', 'Score', '2', 'patherea', 'Patherea', False, 'Assessability, four options (Patherea, Ki-67)', 'balanced accuracy over all-negative and no-tumour fields', False),
    Group('count_patherea', 'Score', '6', 'patherea', 'Patherea', False, 'Counting three classes of cells (Patherea)', 'all three counts within tolerance', False),
    Group('count_ignite', 'Score', '6', 'ignite', 'IGNITE', False, 'Counting three classes of cells (IGNITE)', 'all three counts within tolerance', False),
    Group('lab_er_percent', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: ER positive percentage', 'mean absolute error (lower is better)', True),
    Group('lab_pr_percent', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: PR positive percentage', 'mean absolute error (lower is better)', True),
    Group('lab_ki67_index', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: Ki-67 index', 'mean absolute error (lower is better)', True),
    Group('lab_er_hscore', 'Score', '5, 6', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: ER H-score', 'mean absolute error (lower is better)', True),
    Group('lab_pr_hscore', 'Score', '5, 6', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: PR H-score', 'mean absolute error (lower is better)', True),
    Group('lab_her2_score', 'Score', '5', 'lab', 'Laboratory tiles', True, 'Laboratory tiles: HER2 score', 'exact four-tier score', False),
    Group('rank4_tps_ignite', 'Score', '6', 'ignite', 'IGNITE', False, 'Ranking four fields: PD-L1 TPS (IGNITE)', 'whole order correct', False),
    Group('rank4_deepliif', 'Score', '6', 'deepliif', 'DeepLIIF', True, 'Ranking four fields: positive fraction (DeepLIIF)', 'whole order correct', False),
    Group('rank6_ki67_bcdata', 'Score', '6', 'bcdata', 'BCData', False, 'Ranking six fields: Ki-67 index (BCData)', 'whole order correct', False),
    Group('rank6_ki67_patherea', 'Score', '6', 'patherea', 'Patherea', False, 'Ranking six fields: Ki-67 index of tumour cells (Patherea)', 'whole order correct', False),
    Group('rank6_er_lab', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Ranking six fields: ER (laboratory tiles)', 'whole order correct', False),
    Group('rank6_pr_lab', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Ranking six fields: PR (laboratory tiles)', 'whole order correct', False),
    Group('rank6_ki67_lab', 'Score', '6', 'lab', 'Laboratory tiles', True, 'Ranking six fields: Ki-67 (laboratory tiles)', 'whole order correct', False),
    Group('kb_consistency_pairs', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Consistency pairs: one stain result flipped', 'both questions of a pair correct', False),
    Group('kb_none_or_tie', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'No diagnosis fits, or two cannot be separated', 'accuracy', False),
    Group('kb_pitfall', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Pitfall: marker also positive in an unexpected diagnosis', 'accuracy', False),
    Group('kb_panel_choice', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Panel choice: select the useful markers', 'exactly the useful markers', False),
    Group('kb_scoring_rules', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Scoring rules: two questions on one situation', 'both questions of a pair correct', False),
    Group('kb_panel_reading', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Panel reading: ten near diagnoses or none', 'accuracy', False),
    Group('kb_two_step_chain', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Two steps: the unresolved pair, then the marker that separates it', 'both steps correct', False),
    Group('kb_immunoprofile', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Immunoprofile of a diagnosis: six markers', 'all six correct', False),
    Group('kb_marker_six_tumours', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'One marker in six tumours', 'all six correct', False),
    Group('kb_scoring_cases', 'Know', 'K', 'knowledge', 'IHCBench (text questions)', False, 'Case-based scoring-rule questions', 'accuracy', False),
]

BY_ID = {g.id: g for g in GROUPS}
PARTS = ("Read", "Score", "Know")

assert len(GROUPS) == 38
