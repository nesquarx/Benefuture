#!/usr/bin/env python3
"""Writes `data/library/sources/source_first_plan.json`: the reviewed plan of the source-first round (LI.137, LI.64).

The plan says, per official table, which dimension holds the indicator classes, which other dimensions are held fixed (so the class is the table's own granularity: no
Cartesian splits), which classes are kept (disjoint, event-like; never an aggregate that repeats its parts, never the absence of the event), the whole-population denominator group, the
confidence and the fit statement, and the field each class serves (LI.130/131). It holds no rate, url or quote: those come from the cached cube (`tools/fetch_source_tables.py`) and the
code that reads it (`lifeimage/source_first.py`). Edit this file, rerun it, review the diff.

  python3 tools/build_source_first_plan.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "library" / "sources" / "source_first_plan.json"
GEO = {"geo": "EU27_2020"}

# education fields by ISCED-F 2013 broad code (LI.130/131; the arts at lower weight): the field a class serves
EDU_FIELD_RULES = [["F01", "education"], ["F02", "arts"], ["F03", "academia"], ["F042", "policy"], ["F05", "science"], ["F06", "science"], ["F07", "science"], ["F08", "science"], ["F09", "health"]]
NOT_ELSEWHERE = r"not elsewhere classified|not further defined|n\.e\.c|inter-disciplinary|Generic"


CACHED = {"hlth_ehis_cd1e", "hlth_ehis_pa8e", "hlth_ehis_ic1e", "hlth_ehis_mh1e", "hlth_ehis_pa1e"}  # already in the registry (fetched earlier, their locators name them): never refetched


def ehis(name, what, field="health", include=None, exclude=None, parts=None, pop="15+", conf=0.8, fixed_extra=None, flow="stock", fit=None, year_min=2019):
    fixed = {**GEO, "isced11": "TOTAL", "age": "TOTAL", "sex": "T", "unit": "PC"}
    fixed.update(fixed_extra or {})
    fixed = {k: v for k, v in fixed.items() if v is not None}
    return {"topic": what.split(":")[0].replace("{label}", "").strip(), "id": name, "table": name, "cache": name, "cached": name in CACHED, "kind": "rate_pct", "population": pop, "fixed": fixed, "include": include or {}, "exclude": exclude or {}, "what": what, "field": field, "parts": parts or {},
            "confidence": conf, "stock_or_flow": flow, "min_year": year_min, "survey": "European Health Interview Survey (EHIS) wave 3, 2019",
            "fit": fit or "Share of residents aged 15 and over who report this in the survey, taken as the share of the whole population (denominator: EU-27 residents aged 15 and over). Self-reported; the survey's reference period is the class label's own."}


TABLES = [
    # ---- education (LI.130): tertiary students and graduates by narrow field of study (ISCED-F 2013, three-digit codes) ----
    {"ages": [19, 21, 23, 25, 28], "id": "educ_uoe_enrt03", "table": "educ_uoe_enrt03", "cache": "educ_uoe_enrt03", "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "isced11": "ED5-8", "sex": "T", "unit": "NR"}, "include": {"iscedf13": r"^F\d{2,4}$"}, "exclude": {"iscedf13": [r"^F00\d*$"]}, "leaf_only": True, "exclude_label": NOT_ELSEWHERE,
     "what": "was enrolled in a tertiary education programme (short-cycle, bachelor's, master's or doctoral) in the field: {label}", "field_rules": EDU_FIELD_RULES, "field": "education",
     "confidence": 0.75, "stock_or_flow": "stock", "min_year": 2019, "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Students enrolled in tertiary education in the field in the reference year, over the EU-27 population on 1 January of that year. A count of students, not of persons ever enrolled: a stock for one year."},
    {"ages": [22, 23, 24, 26, 29], "id": "educ_uoe_grad02_ed58", "table": "educ_uoe_grad02", "cache": "educ_uoe_grad02_ed5to8", "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "isced11": "ED5-8", "sex": "T", "unit": "NR"}, "include": {"iscedf13": r"^F\d{2,4}$"}, "exclude": {"iscedf13": [r"^F00\d*$"]}, "leaf_only": True, "exclude_label": NOT_ELSEWHERE,
     "what": "graduated from a tertiary education programme (short-cycle, bachelor's, master's or doctoral) in the field: {label}", "field_rules": EDU_FIELD_RULES, "field": "education",
     "confidence": 0.75, "stock_or_flow": "flow", "min_year": 2019, "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Tertiary graduates in the field in the reference year, over the EU-27 population on 1 January of that year. A count of graduations (a person with two awards counts twice): a flow for one year."},
    {"ages": [29, 31, 34, 38], "id": "educ_uoe_grad02_ed8", "table": "educ_uoe_grad02", "cache": "educ_uoe_grad02", "cached": True, "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "isced11": "ED8", "sex": "T", "unit": "NR"}, "include": {"iscedf13": r"^F\d{2,3}$"}, "exclude": {"iscedf13": [r"^F00\d*$"]}, "leaf_only": True, "exclude_label": NOT_ELSEWHERE,
     "what": "earned a doctoral degree (or equivalent) in the broad field: {label}", "field_rules": [["F01", "education"], ["F02", "arts"], ["F03", "academia"], ["F05", "science"], ["F06", "science"], ["F07", "science"], ["F08", "science"], ["F09", "health"]],
     "field": "academia", "confidence": 0.78, "stock_or_flow": "flow", "min_year": 2019, "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Doctoral graduates in the broad field in the reference year, over the EU-27 population on 1 January of that year (a flow for one year)."},
    {"ages": [12, 13, 14], "id": "educ_uoe_lang01", "table": "educ_uoe_lang01", "cache": "educ_uoe_lang01", "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "isced11": "ED2", "unit": "NR"}, "include": {"language": r"^[A-Z]{3}$"}, "exclude": {"language": ["TOTAL", "OTH", "NON", "NLNG", "NOTSTU"]}, "exclude_label": r"^Total|None|Other|no foreign",
     "what": "studied this modern foreign language as a pupil in lower secondary school: {label}", "field": "education", "confidence": 0.72, "stock_or_flow": "stock", "min_year": 2019,
     "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Lower-secondary pupils studying the language in the reference year, over the EU-27 population on 1 January (a stock for one year; a pupil studying two languages counts once per language)."},
    # ---- early childhood (LI.131) ----
    {"id": "educ_uoe_enrp02", "table": "educ_uoe_enrp02", "cache": "educ_uoe_enrp02", "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "isced11": "ED0", "sex": "T", "unit": "NR"}, "include": {"age": r"^Y(_LT2|2|3|4|5)$"}, "exclude": {}, "what": "was a child of this age enrolled in early childhood education: {label}",
     "field": "early_childhood", "confidence": 0.78, "stock_or_flow": "stock", "min_year": 2019, "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Children of this age enrolled in early childhood education (ISCED 0) in the reference year, over the EU-27 population on 1 January (a stock for one year)."},
    {"ages": [28, 35, 42, 50, 57], "id": "educ_uoe_perp01", "table": "educ_uoe_perp01", "cache": "educ_uoe_perp01", "kind": "count_per_pop", "population": "total",
     "fixed": {**GEO, "age": "TOTAL", "sex": "T", "unit": "NR"}, "include": {"isced11": r"^(ED01|ED02|ED1|ED2|ED3|ED5-8)$"}, "exclude": {},
     "what": "worked as a classroom teacher or academic staff member at this level of education: {label}", "field": "education",
     "field_rules": [["ED01", "early_childhood"], ["ED02", "early_childhood"], ["ED5-8", "academia"]], "confidence": 0.75, "stock_or_flow": "stock", "min_year": 2019,
     "survey": "UNESCO-OECD-Eurostat (UOE) data collection on education systems",
     "fit": "Classroom teachers and academic staff at the level in the reference year (head count), over the EU-27 population on 1 January. A teaching post held at the time, a stock."},
    # ---- health ----
    {"id": "hlth_co_proc3", "table": "hlth_co_proc3", "cache": "hlth_co_proc3", "kind": "count_per_pop", "population": "total", "fixed": {**GEO, "icha_hc": "TOT_PAT", "unit": "NR"},
     "include": {"icd9cm": r".+"}, "exclude": {}, "what": "had this surgical procedure in a hospital as a patient: {label}", "field": "health", "confidence": 0.7, "stock_or_flow": "flow", "min_year": 2019,
     "survey": "Eurostat health care activities (hospital procedures, in-patient, day and out-patient)",
     "fit": "Procedures performed in the reference year (all patient types), over the EU-27 population on 1 January. A procedure count, not a count of persons (a person may have more than one): a flow for one year."},
    ehis("hlth_ehis_am1e", "visited a health professional within the last year: {label}", include={"duration": ["Y_LT1"]}, exclude={"isco08": ["OC221"]}),
    ehis("hlth_ehis_am2e", "had consultations with a doctor in the survey's reference period: {label}", include={"n_contact": ["1", "2", "GE3"]}, exclude={"isco08": ["OC221"]}),
    ehis("hlth_ehis_am6e", "consulted a mental health or rehabilitative care professional: {label}"),
    ehis("hlth_ehis_am7e", "used home care services"),
    ehis("hlth_ehis_ho1e", "was admitted to hospital as a patient: {label}"),
    ehis("hlth_ehis_ac1e", "was injured in an accident: {label}", exclude={"accident": ["HOM_LEIS"]}, parts={"HOM_LEIS": ["HOM", "LEIS"]}),
    ehis("hlth_ehis_ac2e", "received medical care after an injury in an accident: {label}", include={"hlthcare": ["HC_AMB", "HC_HOSP"]}),
    ehis("hlth_ehis_pa2e", "had a preventive health check within the last year: {label}", include={"duration": ["Y_LT1"]}),
    ehis("hlth_ehis_pa5e", "had a colorectal cancer screening test within the last year: {label}", include={"duration": ["Y_LT1"]}),
    ehis("hlth_ehis_pa6e", "had a colonoscopy within the last year: {label}", include={"duration": ["Y_LT1"]}),
    ehis("hlth_ehis_un1e", "went without needed health care for a reason: {label}", exclude={"reason": ["FIN_DST_TRA_WAIT"]}),
    ehis("hlth_ehis_un2e", "went without needed care for financial reasons: {label}", exclude={"hlthcare": ["TOTAL"]}),
    ehis("hlth_ehis_md1e", "used prescribed medicines"),
    ehis("hlth_ehis_md2e", "used non-prescribed medicines"),
    ehis("hlth_ehis_aw1e", "was absent from work because of their own health problem"),
    ehis("hlth_ehis_pe3e", "did this physical activity outside work: {label}"),
    ehis("hlth_ehis_pe6e", "walked or cycled at least 30 minutes a day"),
    ehis("hlth_ehis_pe9e", "did both aerobic and muscle-strengthening physical activity at the recommended level", include={"physact": ["MV_AERO_MSC"]}),
    ehis("hlth_ehis_fv3e", "ate five or more portions of fruit and vegetables in a day", include={"n_portion": ["GE5"]}),
    ehis("hlth_ehis_fv1e", "ate this at least once a day: {label}", include={"frequenc": ["GE1D"]}),
    ehis("hlth_ehis_fv5e", "drank pure fruit or vegetable juice at least once a day", include={"frequenc": ["GE1D"]}),
    ehis("hlth_ehis_fv7e", "drank sugar-sweetened soft drinks at least once a day", include={"frequenc": ["GE1D"]}),
    ehis("hlth_ehis_sk1e", "smoked tobacco: {label}", include={"smoking": ["SM_DAY", "SM_OCC"]}),
    ehis("hlth_ehis_sk6e", "used electronic cigarettes: {label}", include={"frequenc": ["DAY", "OCC"]}),
    ehis("hlth_ehis_al1e", "drank alcohol: {label}", include={"frequenc": ["DAY", "WEEK", "MTH", "LT1M"]}),
    ehis("hlth_ehis_al3e", "drank heavily on one occasion: {label}", include={"frequenc": ["GE1W", "MTH", "LT1M"]}),
    ehis("hlth_ehis_ic1e", "provided informal care or assistance at least once a week: {label}", include={"assist": ["PROV_R", "PROV_NR"]}, flow="stock"),
    ehis("hlth_ehis_cd1e", "reported living with this long-standing condition: {label}", exclude={"hlth_pb": ["TOTAL"]}, fixed_extra={"unit": "PC"}),
    ehis("hlth_ehis_pa8e", "women: had a cervical smear test within the last year: {label}", include={"duration": ["Y_LT1"]}, pop="F15+", fixed_extra={"sex": None}),
    ehis("hlth_ehis_pa7e", "women: had a breast X-ray examination within the last year: {label}", include={"duration": ["Y_LT1"]}, pop="F15+", fixed_extra={"sex": None}),
    ehis("hlth_ehis_mh1e", "reported depressive symptoms: {label}", include={"hlth_pb": ["DPR_MJR", "DPR_OTH"]}, fixed_extra={"unit": None, "sex": "T"}),
    ehis("hlth_ehis_pa1e", "was vaccinated against influenza"),
    {"id": "hetus_tus_00age_ptp_rt", "table": "tus_00age", "cache": "hetus_tus_00age_ptp_rt", "cached": True, "kind": "hetus_median", "population": "15+", "fixed": {"age": "TOTAL", "sex": "T", "unit": "PTP_RT"},
     "include": {"acl00": r"^AC"}, "exclude": {}, "leaf_only": True, "exclude_label": r"Total|unspecified|Other and/or",
     "what": "did this on an average day: {label}", "field": "other", "field_rules": [["AC21", "education"], ["AC22", "education"], ["AC41", "policy"], ["AC42", "policy"], ["AC52", "arts"], ["AC72", "arts"], ["AC81", "arts"], ["AC82", "arts"]],
     "confidence": 0.78, "stock_or_flow": "flow", "min_year": 2000, "survey": "Harmonised European Time Use Surveys (HETUS)",
     "fit": "Median over the countries with a figure of the share of people aged 15 and over who did this activity on an average diary day, taken as the share of the whole population (denominator: EU-27 residents aged 15 and over). A per-day participation rate, a flow for one day."},
    {"id": "crim_pris_cap", "table": "crim_pris_cap", "cache": "crim_pris_cap", "cached": True, "kind": "sum_over_countries", "population": "total", "fixed": {"indic_cr": "PRIS_ACT_CAP", "unit": "NR"}, "include": {}, "exclude": {},
     "what": "was held in a prison or other penal institution", "field": "policy", "confidence": 0.7, "stock_or_flow": "stock", "min_year": 2019, "survey": "Eurostat crime and criminal justice statistics",
     "fit": "Persons held in prison on the reference date, summed over the EU-27 countries with a figure, over the same countries' population."},
    {"ages": [27, 35, 43, 51, 58], "id": "lfsa_egai2d", "table": "lfsa_egai2d", "cache": "lfsa_egai2d", "kind": "count_per_pop", "population": "total", "scale": 1000, "expect": {"unit": "THS_PER"},
     "fixed": {**GEO, "sex": "T", "age": "Y_GE15", "unit": "THS_PER"}, "include": {"isco08": r"^OC\d{2}$"}, "exclude": {}, "exclude_label": r"not elsewhere|armed forces",
     "what": "worked in this occupation (ISCO-08 two-digit group): {label}", "field": "other",
     "field_rules": [["OC11", "policy"], ["OC21", "science"], ["OC22", "health"], ["OC23", "education"], ["OC25", "science"], ["OC26", "arts"], ["OC31", "science"], ["OC32", "health"], ["OC34", "arts"], ["OC53", "health"]],
     "confidence": 0.8, "stock_or_flow": "stock", "min_year": 2019, "survey": "EU labour force survey (employed persons by detailed occupation)",
     "fit": "Employed persons aged 15 and over in the occupation group in the reference year (thousand persons, times 1000), over the EU-27 population on 1 January. A job held at the time, a stock."},
    {"ages": [30, 38, 45, 52], "id": "hrst_st_ncat", "table": "hrst_st_ncat", "cache": "hrst_st_ncat", "kind": "rate_pct", "population": "25-64", "fixed": {**GEO, "sex": "T", "age": "Y25-64", "unit": "PC_POP"},
     "include": {"category": ["HRSTE", "HRSTO", "SE"]}, "exclude": {}, "what": "belonged to the human resources in science and technology: {label}", "field": "science", "confidence": 0.75, "stock_or_flow": "stock", "min_year": 2019,
     "survey": "EU labour force survey (human resources in science and technology, Canberra Manual categories)",
     "fit": "Share of residents aged 25 to 64 in the category in the reference year, taken as the share of the whole population (denominator: EU-27 residents aged 25 to 64). A status held at the time."},
    {"id": "cult_emp_art", "table": "cult_emp_art", "cache": "cult_emp_art", "kind": "count_per_pop", "population": "total", "scale": 1000, "expect": {"unit": "THS_PER"}, "fixed": {**GEO}, "include": {}, "exclude": {},
     "what": "worked as a creative or performing artist, author, journalist or linguist", "field": "arts", "confidence": 0.75, "stock_or_flow": "stock", "min_year": 2019,
     "survey": "EU labour force survey (cultural employment)",
     "fit": "Persons working as creative and performing artists, authors, journalists and linguists in the reference year (thousand persons, times 1000), over the EU-27 population on 1 January. A job held at the time."},
    # ---- online life (policy: e-government; education: learning online; health; arts) ----
    {"id": "isoc_ciegi_ac", "table": "isoc_ciegi_ac", "cache": "isoc_ciegi_ac", "kind": "rate_pct", "population": "16-74", "fixed": {**GEO, "ind_type": "IND_TOTAL", "unit": "PC_IND"},
     "include": {"indic_is": ["I_IGOV12FM2", "I_IGOV12IF2", "I_IGOVAPR", "I_IGOVBE", "I_IGOVIDB", "I_IGOVIP", "I_IGOVODC", "I_IGOVPOST", "I_IGOVRCC", "I_IGOVTAX2"]}, "exclude": {},
     "topic": "government public authority", "what": "used a public authority's website or app: {label}", "field": "policy", "confidence": 0.78, "stock_or_flow": "flow", "min_year": 2019, "survey": "Eurostat survey on ICT usage in households and by individuals",
     "fit": "Share of individuals aged 16 to 74 who did this over the internet in the survey's reference period (named in the class label), taken as the share of the whole population (denominator: EU-27 residents aged 16 to 74, the age-16 band approximated from the 15-19 band)."},
    {"id": "isoc_ci_ac_i", "table": "isoc_ci_ac_i", "cache": "isoc_ci_ac_i", "kind": "rate_pct", "population": "16-74", "fixed": {**GEO, "ind_type": "IND_TOTAL", "unit": "PC_IND"},
     "include": {"indic_is": ["I_IHIF", "I_IUAPR", "I_IUCPP", "I_IUJOB", "I_IUMAPP", "I_IUMUSS1", "I_IUNW1", "I_IUOLC", "I_IUOLM", "I_IUOCIS1", "I_IUOFE", "I_IUOPP", "I_IUOW", "I_IUPCAST",
                                  "I_IUPDG", "I_IUIFSP", "I_IHIFMH", "I_IUOHC", "I_IUEM", "I_IUCHAT1", "I_IUPH1"]}, "exclude": {},
     "topic": "internet online", "what": "used the internet for this: {label}", "field": "other", "field_by_code": {"I_IHIF": "health", "I_IUAPR": "health", "I_IHIFMH": "health", "I_IUOHC": "health", "I_IUMAPP": "health", "I_IUCPP": "policy", "I_IUOLC": "education",
                                                                               "I_IUOLM": "education", "I_IUOCIS1": "education", "I_IUOFE": "education", "I_IUOPP": "education", "I_IUOW": "education", "I_IUMUSS1": "arts",
                                                                               "I_IUPCAST": "arts", "I_IUNW1": "other", "I_IUIFSP": "health", "I_IUJOB": "other"},
     "confidence": 0.78, "stock_or_flow": "flow", "min_year": 2019, "survey": "Eurostat survey on ICT usage in households and by individuals",
     "fit": "Share of individuals aged 16 to 74 who did this over the internet in the survey's reference period (named in the class label), taken as the share of the whole population (denominator: EU-27 residents aged 16 to 74, the age-16 band approximated from the 15-19 band)."},
    # ---- culture, volunteering, reading (arts, policy) ----
    {"id": "ilc_scp03", "table": "ilc_scp03", "cache": "ilc_scp03", "kind": "rate_pct", "population": "16+", "fixed": {**GEO, "isced11": "TOTAL", "age": "Y_GE16", "sex": "T", "unit": "PC", "frequenc": "GE1"},
     "include": {"acl00": ["AC521", "AC525"]}, "exclude": {}, "what": "took part in this cultural or sport activity at least once in the year: {label}", "field": "arts", "field_by_code": {"AC525": "other"},
     "confidence": 0.8, "stock_or_flow": "flow", "min_year": 2015, "survey": "EU statistics on income and living conditions (EU-SILC), social and cultural participation module",
     "fit": "Share of residents aged 16 and over who did this at least once in the last 12 months, taken as the share of the whole population (denominator: EU-27 residents aged 16 and over, the age-16 band approximated from the 15-19 band)."},
    {"id": "ilc_scp07", "table": "ilc_scp07", "cache": "ilc_scp07", "kind": "rate_pct", "population": "16+", "fixed": {**GEO, "isced11": "TOTAL", "age": "Y_GE16", "sex": "T", "unit": "PC"},
     "include": {"frequenc": ["WEEK", "SEV_M", "1M"]}, "exclude": {}, "what": "practised an artistic activity (such as playing, singing, drawing, writing or dancing) with this frequency: {label}", "field": "arts",
     "confidence": 0.75, "stock_or_flow": "stock", "min_year": 2015, "survey": "EU statistics on income and living conditions (EU-SILC), social and cultural participation module",
     "fit": "Share of residents aged 16 and over who practised artistic activities with this frequency, taken as the share of the whole population (denominator: EU-27 residents aged 16 and over, the age-16 band approximated)."},
    {"id": "ilc_scp19", "table": "ilc_scp19", "cache": "ilc_scp19", "kind": "rate_pct", "population": "16+", "fixed": {**GEO, "isced11": "TOTAL", "age": "Y_GE16", "sex": "T", "unit": "PC"},
     "include": {"acl00": ["AC41A", "AC43A"]}, "exclude": {}, "what": "took part in this civic activity in the last year: {label}", "field": "policy", "confidence": 0.8, "stock_or_flow": "flow", "min_year": 2015,
     "survey": "EU statistics on income and living conditions (EU-SILC), social and cultural participation module",
     "fit": "Share of residents aged 16 and over who did this in the last 12 months, taken as the share of the whole population (denominator: EU-27 residents aged 16 and over, the age-16 band approximated)."},
    {"id": "ilc_scp27", "table": "ilc_scp27", "cache": "ilc_scp27", "kind": "rate_pct", "population": "16+", "fixed": {**GEO, "isced11": "TOTAL", "age": "Y_GE16", "sex": "T", "unit": "PC"},
     "include": {"n_book": ["LT5", "5-9", "GE10"]}, "exclude": {}, "what": "read books in the last 12 months: {label}", "field": "arts", "confidence": 0.8, "stock_or_flow": "flow", "min_year": 2015,
     "survey": "EU statistics on income and living conditions (EU-SILC), social and cultural participation module",
     "fit": "Share of residents aged 16 and over who read this many books in the last 12 months, taken as the share of the whole population (denominator: EU-27 residents aged 16 and over, the age-16 band approximated)."},
    {"id": "pat_ep_ntec", "table": "pat_ep_ntec", "cache": "pat_ep_ntec", "kind": "count_per_pop", "population": "total", "fixed": {**GEO, "unit": "NR"}, "include": {"ipc": r"^(AVI|CAB|CTE|LSR|MGE|SMC)$"}, "exclude": {},
     "what": "was named on a patent application filed at the European Patent Office in the technology field: {label}", "field": "science", "confidence": 0.62, "stock_or_flow": "flow", "min_year": 2010,
     "survey": "Eurostat patent statistics (European Patent Office applications by priority year, high-technology fields)",
     "fit": "High-technology patent applications in the field in the reference year (2013, the last year of this historical table), over the EU-27 population on 1 January. Applications, not persons: one application may name several inventors and a person several applications; a count read as a rarity of the act, at low confidence."},
]


def main():
    plan = {"version": 1, "geo": "EU27_2020", "note": "Reviewed plan; see tools/build_source_first_plan.py. No rate, url or quote is stored here.", "tables": TABLES}
    OUT.write_text(json.dumps(plan, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(TABLES)} planned tables -> {OUT}")


if __name__ == "__main__":
    main()
