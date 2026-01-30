# Claims System Comparison Report

**Generated:** 2026-01-29 21:31:22

## Executive Summary

- **Tables Compared:** 5
- **Total Row Count Difference:** 4,777
- **Records Only in Legacy:** 159
- **Records Only in New System:** 4,936
- **Total Payment Delta:** $2,126,486.42
- **Comparisons with Errors:** 0

### Assessment

⚠️ **New records detected:** 4,936 records exist in the new system but not in legacy. This could indicate duplicate creation or legitimate new data.
⚠️ **Missing records:** 159 records from legacy are missing in the new system. This requires investigation to determine if data loss occurred.
⚠️ **Payment discrepancy:** Total payment difference of $2,126,486.42 detected. Review top differences for potential billing accuracy issues.

## Detailed Results

### beneficiary_2008

**Legacy Table:** `beneficiary_legacy_2008`  
**New System Table:** `beneficiary_newsys_2008`

#### Row Counts

| Metric | Value |
|--------|-------|
| Legacy Rows | 116,352 |
| New System Rows | 116,352 |
| Difference | 0 (+0.00%) |

#### Key Coverage

| Metric | Count |
|--------|-------|
| Keys in Both Systems | 116,303 |
| Keys Only in Legacy | 49 |
| Keys Only in New System | 49 |
| Duplicate Keys (Legacy) | 0 |
| Duplicate Keys (New System) | 0 |

#### Top Field Mismatches

| Column | Mismatch Rate | Severity |
|--------|---------------|----------|
| BENE_BIRTH_DT | 0.05% | LOW |
| PPPYMT_OP | 0.01% | LOW |
| BENRES_OP | 0.01% | LOW |
| BENRES_CAR | 0.01% | LOW |
| MEDREIMB_OP | 0.01% | LOW |
| BENE_HMO_CVRAGE_TOT_MONS | 0.01% | LOW |
| BENRES_IP | 0.01% | LOW |
| PLAN_CVRG_MOS_NUM | 0.01% | LOW |
| PPPYMT_IP | 0.01% | LOW |
| MEDREIMB_IP | 0.01% | LOW |

---

### beneficiary_2009

**Legacy Table:** `beneficiary_legacy_2009`  
**New System Table:** `beneficiary_newsys_2009`

#### Row Counts

| Metric | Value |
|--------|-------|
| Legacy Rows | 114,538 |
| New System Rows | 114,538 |
| Difference | 0 (+0.00%) |

#### Key Coverage

| Metric | Count |
|--------|-------|
| Keys in Both Systems | 114,480 |
| Keys Only in Legacy | 58 |
| Keys Only in New System | 58 |
| Duplicate Keys (Legacy) | 0 |
| Duplicate Keys (New System) | 0 |

#### Top Field Mismatches

| Column | Mismatch Rate | Severity |
|--------|---------------|----------|
| BENE_BIRTH_DT | 0.06% | LOW |
| BENRES_CAR | 0.02% | LOW |
| MEDREIMB_OP | 0.02% | LOW |
| PPPYMT_CAR | 0.02% | LOW |
| BENE_HMO_CVRAGE_TOT_MONS | 0.01% | LOW |
| BENRES_IP | 0.01% | LOW |
| PPPYMT_IP | 0.01% | LOW |
| MEDREIMB_IP | 0.01% | LOW |
| BENE_HI_CVRAGE_TOT_MONS | 0.01% | LOW |
| BENE_SMI_CVRAGE_TOT_MONS | 0.01% | LOW |

---

### beneficiary_2010

**Legacy Table:** `beneficiary_legacy_2010`  
**New System Table:** `beneficiary_newsys_2010`

#### Row Counts

| Metric | Value |
|--------|-------|
| Legacy Rows | 112,754 |
| New System Rows | 112,754 |
| Difference | 0 (+0.00%) |

#### Key Coverage

| Metric | Count |
|--------|-------|
| Keys in Both Systems | 112,702 |
| Keys Only in Legacy | 52 |
| Keys Only in New System | 52 |
| Duplicate Keys (Legacy) | 0 |
| Duplicate Keys (New System) | 0 |

#### Top Field Mismatches

| Column | Mismatch Rate | Severity |
|--------|---------------|----------|
| BENE_BIRTH_DT | 0.05% | LOW |
| PPPYMT_CAR | 0.02% | LOW |
| MEDREIMB_IP | 0.01% | LOW |
| BENRES_OP | 0.01% | LOW |
| MEDREIMB_OP | 0.01% | LOW |
| MEDREIMB_CAR | 0.01% | LOW |
| PPPYMT_IP | 0.01% | LOW |
| BENE_HMO_CVRAGE_TOT_MONS | 0.01% | LOW |
| BENRES_CAR | 0.01% | LOW |
| PPPYMT_OP | 0.01% | LOW |

---

### carrier_1A

**Legacy Table:** `carrier_legacy_1a`  
**New System Table:** `carrier_newsys_1a`

#### Row Counts

| Metric | Value |
|--------|-------|
| Legacy Rows | 2,370,667 |
| New System Rows | 2,373,066 |
| Difference | 2,399 (+0.10%) |

#### Key Coverage

| Metric | Count |
|--------|-------|
| Keys in Both Systems | 2,370,667 |
| Keys Only in Legacy | 0 |
| Keys Only in New System | 2,399 |
| Duplicate Keys (Legacy) | 0 |
| Duplicate Keys (New System) | 0 |

#### Top Field Mismatches

| Column | Mismatch Rate | Severity |
|--------|---------------|----------|
| LINE_NCH_PMT_AMT_1 | 0.22% | MEDIUM |
| LINE_ALOWD_CHRG_AMT_1 | 0.01% | LOW |
| ICD9_DGNS_CD_1 | 0.01% | LOW |
| TAX_NUM_1 | 0.01% | LOW |
| PRF_PHYSN_NPI_1 | 0.01% | LOW |
| HCPCS_CD_1 | 0.01% | LOW |
| CLM_FROM_DT | 0.01% | LOW |
| ICD9_DGNS_CD_2 | 0.01% | LOW |
| HCPCS_CD_2 | 0.00% | LOW |
| DESYNPUF_ID | 0.00% | NONE |

#### Payment Analysis

| Metric | Value |
|--------|-------|
| Legacy Total | $207,292,060.00 |
| New System Total | $208,362,464.76 |
| Delta | $1,070,404.76 |

**Delta Distribution:**

- exact_match: 2,363,315 claims
- over_1000: 1 claims
- under_1: 1,100 claims
- under_10: 4,488 claims
- under_100: 1,697 claims
- under_1000: 66 claims

#### Trends by Year

| Year | Claims | Legacy Total | New System Total | Avg Delta |
|------|--------|--------------|------------------|-----------|
| 2008 | 856,853 | $73,331,440 | $73,309,353 | $-0.03 |
| 2009 | 929,981 | $82,273,840 | $82,249,778 | $-0.03 |
| 2010 | 583,833 | $51,686,780 | $51,670,251 | $-0.03 |

---

### carrier_1B

**Legacy Table:** `carrier_legacy_1b`  
**New System Table:** `carrier_newsys_1b`

#### Row Counts

| Metric | Value |
|--------|-------|
| Legacy Rows | 2,370,668 |
| New System Rows | 2,373,046 |
| Difference | 2,378 (+0.10%) |

#### Key Coverage

| Metric | Count |
|--------|-------|
| Keys in Both Systems | 2,370,668 |
| Keys Only in Legacy | 0 |
| Keys Only in New System | 2,378 |
| Duplicate Keys (Legacy) | 0 |
| Duplicate Keys (New System) | 0 |

#### Top Field Mismatches

| Column | Mismatch Rate | Severity |
|--------|---------------|----------|
| LINE_NCH_PMT_AMT_1 | 0.22% | MEDIUM |
| LINE_ALOWD_CHRG_AMT_1 | 0.01% | LOW |
| ICD9_DGNS_CD_1 | 0.01% | LOW |
| TAX_NUM_1 | 0.01% | LOW |
| PRF_PHYSN_NPI_1 | 0.01% | LOW |
| HCPCS_CD_1 | 0.01% | LOW |
| CLM_FROM_DT | 0.01% | LOW |
| ICD9_DGNS_CD_2 | 0.01% | LOW |
| HCPCS_CD_2 | 0.00% | LOW |
| DESYNPUF_ID | 0.00% | NONE |

#### Payment Analysis

| Metric | Value |
|--------|-------|
| Legacy Total | $207,311,630.00 |
| New System Total | $208,367,711.66 |
| Delta | $1,056,081.66 |

**Delta Distribution:**

- exact_match: 2,363,154 claims
- under_1: 1,137 claims
- under_10: 4,698 claims
- under_100: 1,626 claims
- under_1000: 53 claims

#### Trends by Year

| Year | Claims | Legacy Total | New System Total | Avg Delta |
|------|--------|--------------|------------------|-----------|
| 2008 | 857,461 | $73,205,650 | $73,183,037 | $-0.03 |
| 2009 | 933,083 | $82,938,010 | $82,915,677 | $-0.02 |
| 2010 | 580,124 | $51,167,970 | $51,156,039 | $-0.02 |

---

## Schema and Type Analysis

### Type Mismatches Detected

The following columns have different data types between systems:

| Table | Column | Legacy Type | New System Type |
|-------|--------|-------------|-----------------|
| carrier_1A | CLM_ID | BIGINT | VARCHAR |
| carrier_1B | CLM_ID | BIGINT | VARCHAR |

**Impact:** Type mismatches can cause comparison failures, data truncation, or precision loss. Review columns with INTEGER vs VARCHAR mismatches for potential ID formatting issues.

## Likely Causes of Discrepancies

Based on the analysis, the following issues may be contributing to differences:

### Duplicate Record Creation

The new system contains records not present in legacy, suggesting potential duplicate creation during migration or processing differences.

**Evidence:**
- 4,936 records exist only in new system

**Recommendation:** Investigate whether these are legitimate new records or duplicates created by the migration process.

### Missing Records

Some legacy records are not present in the new system, indicating potential data loss or filtering differences.

**Evidence:**
- 159 records exist only in legacy

**Recommendation:** Review the migration process to identify why these records were not transferred. Check for data quality filters that may have excluded records.

### Type Drift (Integer to String)

Some columns changed from integer to string type, which may cause comparison issues and indicates schema evolution.

**Evidence:**
- CLM_ID changed from BIGINT to VARCHAR
- CLM_ID changed from BIGINT to VARCHAR

**Recommendation:** Ensure consistent type handling in the new system. Consider if ID columns need to preserve leading zeros or special formatting.

### Payment Calculation Differences

Significant payment amount differences between systems suggest different calculation logic or rounding approaches.

**Evidence:**
- Total payment difference: $2,126,486.42

**Recommendation:** Review payment calculation logic in both systems. Check for rounding differences, fee schedule updates, or adjustment application order.

## Appendix

### Files Generated

- `metrics.csv`: High-level comparison metrics for each table pair
- `field_mismatch_rates.csv`: Per-column mismatch rates sorted by severity
- `top_diffs_claims.csv`: Records with largest value differences
- `trends_by_year.csv`: Yearly trend analysis of differences

### Methodology

This comparison uses the following approach:

1. **Key-based matching:** Records are matched using unique identifiers (DESYNPUF_ID for beneficiaries, CLM_ID for claims)
2. **Field-level comparison:** All common columns are compared after type normalization
3. **Payment aggregation:** Line-level payment amounts are summed for total claim value comparison
4. **Trend analysis:** Differences are analyzed by claim year to identify temporal patterns
