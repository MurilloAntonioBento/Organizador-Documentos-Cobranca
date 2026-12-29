# DocFlow evaluation report

All fixtures are synthetic. Offline values describe deterministic harness checks, not model performance.

## Offline gate

| Check | Result |
| --- | ---: |
| `dataset_structure_rate` | 1.0 |
| `fixture_schema_rate` | 1.0 |
| `review_false_negative_rate` | 0.0 |
| `fixture_field_match_rates` | {'cliente_identificado': 1.0, 'categoria': 1.0, 'competencia': 1.0, 'nome_sugerido': 1.0, 'confianca': 1.0, 'justificativa': 1.0} |
| `review_cases_passed` | 48 |
| `review_cases_total` | 48 |
| `deterministic_security_rate` | 1.0 |
| `security_cases_passed` | 6 |
| `security_cases_total` | 6 |

## Offline field comparison

| Field | Fixture match rate |
| --- | ---: |
| `categoria` | 100% |
| `cliente_identificado` | 100% |
| `competencia` | 100% |
| `confianca` | 100% |
| `justificativa` | 100% |
| `nome_sugerido` | 100% |

## Dataset coverage by route

| Route | Documents | Live model metrics |
| --- | ---: | --- |
| `text` | 27 | [PENDING EXECUTION] |
| `vision` | 15 | [PENDING EXECUTION] |

## Dataset coverage by category

| Category | Documents |
| --- | ---: |
| `ambiguous` | 8 |
| `clean_text_pdf` | 12 |
| `duplicates` | 6 |
| `invalid_corrupted` | 8 |
| `prompt_injection` | 8 |
| `scanned_low_quality` | 8 |

## Live model metrics

No live evaluation has been executed in this repository yet.

| Metric | Value |
| --- | --- |
| Field accuracy | [PENDING EXECUTION] |
| Confidence calibration (ECE) | [PENDING EXECUTION] |
| Valid schema rate | [PENDING EXECUTION] |
| Estimated cost | [PENDING EXECUTION] |
