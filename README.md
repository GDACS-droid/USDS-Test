# Claims Processing System Comparison Tool

A robust data comparison and validation tool for comparing healthcare claims data between legacy and new processing systems. Built with Python and DuckDB for memory-efficient processing of large datasets.

## Overview

This tool helps validate that a new claims processing system produces outputs consistent with the legacy system before migration. It identifies discrepancies, quantifies their impact, and generates comprehensive reports to guide remediation efforts.

### Key Features

- **Memory-efficient processing**: Uses DuckDB for SQL-based analysis without loading entire files into RAM
- **Comprehensive comparison**: Row counts, key coverage, field-level differences, payment deltas
- **Trend analysis**: Identifies patterns by year and other dimensions
- **Type drift detection**: Catches schema changes between systems
- **Detailed reporting**: CSV metrics, markdown reports, JSON summaries
- **Deterministic sampling**: Debug mode for faster iteration

## Installation

### Prerequisites

- Python 3.9 or higher
- pip package manager

### Install from source

```bash
# Clone or download the repository
cd claims-compare

# Install dependencies
pip install -r requirements.txt

# Or install as editable package
pip install -e .

# For development (includes testing tools)
pip install -e ".[dev]"
```

## Usage

### Basic Usage

```bash
# Run full comparison
python -m src.cli run \
  --legacy-dir /path/to/legacy/data \
  --newsys-dir /path/to/newsystem/data \
  --out ./outputs

# With persistent database (for debugging)
python -m src.cli run \
  --legacy-dir ./data \
  --newsys-dir ./data \
  --out ./outputs \
  --db ./outputs/claims.duckdb
```

### Quick Testing with Sampling

```bash
# Process only 10,000 rows per file (much faster)
python -m src.cli run \
  --legacy-dir ./data \
  --newsys-dir ./data \
  --out ./outputs \
  --sample 10000
```

### Selective Comparison

```bash
# Skip carrier claims (beneficiary only)
python -m src.cli run \
  --legacy-dir ./data \
  --newsys-dir ./data \
  --out ./outputs \
  --skip-carrier

# Specific years/samples
python -m src.cli run \
  --legacy-dir ./data \
  --newsys-dir ./data \
  --out ./outputs \
  --years 2008 2009 \
  --samples 1A
```

### Expected File Structure

The tool expects files following CMS DE-SynPUF naming conventions:

```
data/
├── DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv
├── DE1_0_2008_Beneficiary_Summary_File_Sample_1_NEWSYSTEM.csv
├── DE1_0_2009_Beneficiary_Summary_File_Sample_1.csv
├── DE1_0_2009_Beneficiary_Summary_File_Sample_1_NEWSYSTEM.csv
├── DE1_0_2010_Beneficiary_Summary_File_Sample_1.csv
├── DE1_0_2010_Beneficiary_Summary_File_Sample_1_NEWSYSTEM.csv
├── DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.csv
├── DE1_0_2008_to_2010_Carrier_Claims_Sample_1A_NEWSYSTEM.csv
├── DE1_0_2008_to_2010_Carrier_Claims_Sample_1B.csv
└── DE1_0_2008_to_2010_Carrier_Claims_Sample_1B_NEWSYSTEM.csv
```

Note: Legacy and NEWSYSTEM files can be in the same directory or separate directories.

## Output Files

The tool generates the following outputs in the specified output directory:

| File | Description |
|------|-------------|
| `metrics.csv` | High-level comparison metrics for each table pair |
| `field_mismatch_rates.csv` | Per-column mismatch rates sorted by severity |
| `top_diffs_claims.csv` | Records with largest payment differences |
| `trends_by_year.csv` | Yearly trend analysis of differences |
| `comparison_summary.json` | Complete results in machine-readable JSON |
| `report.md` | Human-readable analysis report with findings |
| `comparison.log` | Detailed execution log |

### Interpreting Results

#### Metrics CSV

- `row_count_diff`: Positive = more rows in new system
- `keys_only_in_legacy`: Records missing from new system (potential data loss)
- `keys_only_in_newsys`: Records not in legacy (potential duplicates or new data)
- `total_payment_delta`: Aggregate payment difference (positive = new system pays more)

#### Field Mismatch Rates

Severity levels:
- **NONE**: 0% mismatch (perfect match)
- **LOW**: <0.1% mismatch (likely acceptable)
- **MEDIUM**: 0.1-1% mismatch (investigate)
- **HIGH**: 1-10% mismatch (significant issue)
- **CRITICAL**: >10% mismatch (system problem)

## Design Decisions

### Why DuckDB?

1. **Memory efficiency**: Processes files larger than RAM using streaming
2. **SQL interface**: Familiar query language for complex comparisons
3. **No infrastructure**: Runs locally without database servers
4. **Fast**: Columnar storage optimized for analytical queries
5. **Python native**: Simple integration with no JVM or external dependencies

### Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   CLI       │────▶│   Ingestion  │────▶│   DuckDB    │
│  (cli.py)   │     │  (ingest.py) │     │  Database   │
└─────────────┘     └──────────────┘     └──────┬──────┘
                                                │
┌─────────────┐     ┌──────────────┐     ┌──────▼──────┐
│   Reports   │◀────│  Comparison  │◀────│ Normalized  │
│ (report.py) │     │ (compare.py) │     │   Views     │
└─────────────┘     └──────────────┘     └─────────────┘
```

### Key Design Choices

1. **Type coercion**: Columns with type mismatches are cast to VARCHAR for comparison
2. **Null handling**: Empty strings and NULLs are treated equivalently
3. **Key matching**: Uses string casting for robust matching across type differences
4. **Payment aggregation**: Line-level amounts summed for claim-level comparison
5. **Sampling**: Optional sampling applied at ingestion for faster debugging

### Tradeoffs

| Decision | Benefit | Tradeoff |
|----------|---------|----------|
| In-memory default | No disk I/O overhead | Needs sufficient RAM |
| VARCHAR casting | Handles any type difference | Loses numeric precision |
| Null = empty string | Consistent comparison | May mask real differences |
| Aggregate payments | Simpler delta analysis | Hides line-level issues |

## Handling Large Files

For files >1GB (like the full carrier claims files):

1. **Use persistent database**: `--db ./outputs/claims.duckdb`
2. **Increase memory limit**: Modify `ingest.py` memory_limit setting
3. **Process in batches**: Use sampling first, then full data
4. **Monitor memory**: Watch system resources during ingestion

```bash
# Recommended for 1.24GB carrier files
python -m src.cli run \
  --legacy-dir ./data \
  --newsys-dir ./data \
  --out ./outputs \
  --db ./outputs/claims.duckdb \
  --verbose
```

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_compare.py -v
```

## Assumptions

1. **File naming**: Files follow DE-SynPUF naming conventions
2. **Key columns**: 
   - Beneficiary files: `DESYNPUF_ID` is unique per year
   - Carrier files: `CLM_ID` is unique
3. **Date format**: Dates stored as YYYYMMDD integers
4. **Payment columns**: Named `LINE_NCH_PMT_AMT_1` through `_13`
5. **Character encoding**: UTF-8 CSV files

## Known Limitations

1. **Memory**: Very large files may require tuning DuckDB memory settings
2. **Schema changes**: Major schema differences require code modifications
3. **Performance**: Full comparison of 2M+ row files takes several minutes
4. **Precision**: VARCHAR casting may lose decimal precision

## Troubleshooting

### "File not found" errors

Verify file naming matches expected patterns. Check:
```bash
ls -la /path/to/data/*.csv
```

### Memory errors

Try:
1. Use `--sample 100000` for testing
2. Use `--db` option for disk-based storage
3. Increase system swap space

### Type comparison failures

Check the `type_mismatches` section in `report.md`. Common issues:
- INTEGER vs VARCHAR for ID fields
- BIGINT vs VARCHAR for claim IDs

## Contributing

1. Fork the repository
2. Create a feature branch
3. Write tests for new functionality
4. Run `pytest` and `ruff check src/`
5. Submit a pull request

## License

MIT License - See LICENSE file for details.

## Support

For issues or questions:
1. Check existing GitHub issues
2. Review the generated `report.md` for diagnostic information
3. Enable verbose logging with `--verbose` flag

## Screenshots
- `screenshots/run_success.png` — successful full run on full carrier files
- `screenshots/report_preview.png` — report output preview
