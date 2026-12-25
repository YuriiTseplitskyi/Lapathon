"""
The prepared answers of the LLM stand-in, written by hand for the family in family.json.

They follow the output formats and the risk rules of the agent's prompts. Asset values are
the middle of the ranges in INCOME_ASSETS_ANALYZER_PROMPT. The answers come in the shapes a
model really uses: a fenced block with text around it, and bare JSON.
"""

FAMILY = """
The birth records link five persons.

```json
{
  "target_person": {"person_id": ["D1"], "full_name": "ПРИКЛАДЕНКО ТЕСТ ЗРАЗКОВИЧ", "birth_date": "1980-01-01"},
  "immediate_family": {
    "mother": {"person_id": ["D2", "D6"], "full_name": "ПРИКЛАДЕНКО ВИГАДАНА МАКЕТІВНА", "confidence": "high", "evidence": ["birth_event:E1"]},
    "father": {"person_id": ["D3"], "full_name": "ПРИКЛАДЕНКО ЗРАЗОК ШАБЛОНОВИЧ", "confidence": "high", "evidence": ["birth_event:E1"]},
    "spouse": {"person_id": ["D4"], "full_name": "ПРИКЛАДЕНКО ДЕМОНСТРАЦІЯ УМОВНІВНА", "confidence": "medium", "evidence": ["birth_event:E2"], "missing_evidence": ["no_marriage_event"]},
    "children": [{"person_id": ["D5"], "full_name": "ПРИКЛАДЕНКО ПРИКЛАД ТЕСТОВИЧ", "confidence": "high", "evidence": ["birth_event:E2"]}],
    "siblings": []
  },
  "extended_family": {},
  "in_laws": {},
  "same_person_records": [],
  "uncertain_relationships": []
}
```
"""

INCOME_ASSETS = """
```json
{
  "risk_level": "CRITICAL",
  "summary": "The mother declared 120,000 UAH in 2021-2023 and in 2022 registered a house and a 2022 LAND CRUISER worth about 4,500,000 UAH.",
  "total_declared_income": {
    "amount_uah": 2580000,
    "period": "2021-2023",
    "breakdown_by_person": [
      {"person_id": ["D1"], "total_income": 960000},
      {"person_id": ["D2", "D6"], "total_income": 120000},
      {"person_id": ["D4"], "total_income": 1500000}
    ]
  },
  "total_estimated_assets": {
    "amount_uah": 4500000,
    "breakdown_by_type": {
      "properties": [{"person_id": ["D2", "D6"], "property_type": "жилий будинок", "acquisition_date": "2022-06-15", "estimated_value": 2000000}],
      "vehicles": [{"person_id": ["D2", "D6"], "make": "TOYOTA", "model": "LAND CRUISER", "year": "2022", "estimated_value": 2500000}]
    }
  },
  "income_assets_ratio": 1.7
}
```
"""

PROXY_OWNERSHIP = """
{
  "proxy_ownership_detected": true,
  "confidence_level": "CRITICAL",
  "summary": "All assets of the family belong to the mother, whose only income is a pension. Her son works for a ministry and owns nothing.",
  "proxy_owners": [
    {"person_id": ["D2", "D6"], "proxy_profile": "elderly_pensioner", "declared_income_total": 120000, "total_asset_value": 4500000, "income_asset_ratio": 37.5}
  ],
  "suspected_beneficiaries": [
    {"person_id": ["D1"], "relationship_to_proxy": "son", "employment_evidence": "Government employee", "likelihood_score": "HIGH"}
  ]
}
"""

SHELL_COMPANY = """
One payer matches the pattern:
{
  "shell_companies_detected": true,
  "confidence_level": "CRITICAL",
  "summary": "A sole proprietor business named after the wife paid 1,500,000 UAH to her alone, and she owns no assets.",
  "shell_companies": [
    {"organization_id": "O3", "shell_company_type": "self_named_entity", "total_income_generated": 1500000, "red_flags": ["organization_name_matches_person", "high_income_single_recipient"]}
  ],
  "beneficial_owners": [
    {"person_id": ["D4"], "personal_income_from_shells": 1500000, "personal_assets_registered": 0, "family_proxy_detected": true, "proxy_person_id": ["D2", "D6"]}
  ]
}
"""

SUMMARY = r"""
```json
{
  "income_vs_assets": "Оцінка: ризик корупційної причетності — критичний\nОпис схеми: Мати задекларувала 120 000 грн за 2021-2023 роки. У 2022 році на неї зареєстровано житловий будинок і TOYOTA LAND CRUISER орієнтовною вартістю 4 500 000 грн.\nГоловний підозрюваний: ПРИКЛАДЕНКО ВИГАДАНА МАКЕТІВНА\nКлючові особи: ПРИКЛАДЕНКО ТЕСТ ЗРАЗКОВИЧ (син)",
  "proxy_ownership": "Оцінка: ризик корупційної причетності — критичний\nОпис схеми: Усі активи родини оформлено на матір-пенсіонерку. Її син працює в міністерстві і не має власних активів.\nГоловний підозрюваний: ПРИКЛАДЕНКО ТЕСТ ЗРАЗКОВИЧ\nКлючові особи: ПРИКЛАДЕНКО ВИГАДАНА МАКЕТІВНА (мати)",
  "shell_company": "Оцінка: ризик корупційної причетності — критичний\nОпис схеми: ФОП, названий іменем дружини, виплатив 1 500 000 грн лише їй. Власних активів вона не має.\nГоловний підозрюваний: ПРИКЛАДЕНКО ДЕМОНСТРАЦІЯ УМОВНІВНА\nКлючові особи: ПРИКЛАДЕНКО ВИГАДАНА МАКЕТІВНА (свекруха)"
}
```
"""
