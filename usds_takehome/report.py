"""
Report generation module for claims comparison tool.

Generates output files: CSV metrics, markdown report, and visualizations.
"""

import csv
import json
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from dataclasses import asdict

from .config import Config, get_config
from .compare import ComparisonResult

logger = logging.getLogger(__name__)


class ReportGenerator:
    """Generates comparison reports in various formats."""
    
    def __init__(self, config: Config, output_dir: Path):
        """
        Initialize the report generator.
        
        Args:
            config: Configuration object
            output_dir: Directory for output files
        """
        self.config = config
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.generated_files = []
    
    def generate_all_reports(self, results: List[ComparisonResult], 
                             profiling_data: Optional[Dict] = None) -> Dict[str, Path]:
        """
        Generate all report files.
        
        Args:
            results: List of comparison results
            profiling_data: Optional profiling data from ingestion
            
        Returns:
            Dictionary mapping report names to file paths
        """
        reports = {}
        
        # Core metrics CSV
        metrics_path = self._generate_metrics_csv(results)
        reports['metrics'] = metrics_path
        
        # Field mismatch rates CSV
        mismatch_path = self._generate_field_mismatch_csv(results)
        reports['field_mismatches'] = mismatch_path
        
        # Top differences CSV
        top_diffs_path = self._generate_top_diffs_csv(results)
        reports['top_diffs'] = top_diffs_path
        
        # Trends CSV
        trends_path = self._generate_trends_csv(results)
        reports['trends'] = trends_path
        
        # Summary markdown report
        report_path = self._generate_markdown_report(results, profiling_data)
        reports['report'] = report_path
        
        # JSON summary for programmatic access
        json_path = self._generate_json_summary(results)
        reports['json_summary'] = json_path
        
        logger.info(f"Generated {len(reports)} report files in {self.output_dir}")
        return reports
    
    def _generate_metrics_csv(self, results: List[ComparisonResult]) -> Path:
        """Generate main metrics CSV file."""
        filepath = self.output_dir / "metrics.csv"
        
        rows = []
        for r in results:
            rows.append({
                'table_pair': r.table_pair,
                'legacy_table': r.legacy_table,
                'newsys_table': r.newsys_table,
                'legacy_row_count': r.legacy_row_count,
                'newsys_row_count': r.newsys_row_count,
                'row_count_diff': r.row_count_diff,
                'row_count_diff_pct': round(r.row_count_diff_pct, 4),
                'keys_only_in_legacy': r.keys_only_in_legacy,
                'keys_only_in_newsys': r.keys_only_in_newsys,
                'keys_in_both': r.keys_in_both,
                'duplicate_keys_legacy': r.duplicate_keys_legacy,
                'duplicate_keys_newsys': r.duplicate_keys_newsys,
                'total_payment_legacy': round(r.total_payment_legacy, 2) if r.total_payment_legacy else 0,
                'total_payment_newsys': round(r.total_payment_newsys, 2) if r.total_payment_newsys else 0,
                'total_payment_delta': round(r.total_payment_delta, 2) if r.total_payment_delta else 0,
                'type_mismatches': len(r.type_mismatches),
                'errors': '; '.join(r.errors) if r.errors else ''
            })
        
        if rows:
            with open(filepath, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        
        self.generated_files.append(filepath)
        logger.info(f"Generated metrics CSV: {filepath}")
        return filepath
    
    def _generate_field_mismatch_csv(self, results: List[ComparisonResult]) -> Path:
        """Generate field mismatch rates CSV."""
        filepath = self.output_dir / "field_mismatch_rates.csv"
        
        rows = []
        for r in results:
            for col, rate in sorted(r.field_mismatch_rates.items(), key=lambda x: -x[1]):
                rows.append({
                    'table_pair': r.table_pair,
                    'column': col,
                    'mismatch_count': r.field_mismatch_counts.get(col, 0),
                    'mismatch_rate_pct': round(rate, 4),
                    'severity': self._classify_severity(rate)
                })
        
        if rows:
            with open(filepath, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=['table_pair', 'column', 'mismatch_count', 
                                                       'mismatch_rate_pct', 'severity'])
                writer.writeheader()
                writer.writerows(rows)
        
        self.generated_files.append(filepath)
        logger.info(f"Generated field mismatch CSV: {filepath}")
        return filepath
    
    def _classify_severity(self, mismatch_rate: float) -> str:
        """Classify mismatch rate severity."""
        if mismatch_rate == 0:
            return 'NONE'
        elif mismatch_rate < 0.1:
            return 'LOW'
        elif mismatch_rate < 1.0:
            return 'MEDIUM'
        elif mismatch_rate < 10.0:
            return 'HIGH'
        else:
            return 'CRITICAL'
    
    def _generate_top_diffs_csv(self, results: List[ComparisonResult]) -> Path:
        """Generate top differences CSV."""
        filepath = self.output_dir / "top_diffs_claims.csv"
        
        rows = []
        for r in results:
            for diff in r.top_diffs:
                row = {
                    'table_pair': r.table_pair,
                    **diff
                }
                rows.append(row)
        
        if rows:
            # Get all unique keys across all rows
            all_keys = set()
            for row in rows:
                all_keys.update(row.keys())
            
            with open(filepath, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=sorted(all_keys))
                writer.writeheader()
                writer.writerows(rows)
        
        self.generated_files.append(filepath)
        logger.info(f"Generated top diffs CSV: {filepath}")
        return filepath
    
    def _generate_trends_csv(self, results: List[ComparisonResult]) -> Path:
        """Generate trends analysis CSV."""
        filepath = self.output_dir / "trends_by_year.csv"
        
        rows = []
        for r in results:
            for year, data in r.trends_by_year.items():
                rows.append({
                    'table_pair': r.table_pair,
                    'year': year,
                    'claim_count': data.get('claim_count', 0),
                    'legacy_total': round(data.get('legacy_total', 0), 2),
                    'newsys_total': round(data.get('newsys_total', 0), 2),
                    'total_abs_delta': round(data.get('total_abs_delta', 0), 2),
                    'avg_delta': round(data.get('avg_delta', 0), 4)
                })
        
        if rows:
            with open(filepath, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=['table_pair', 'year', 'claim_count',
                                                       'legacy_total', 'newsys_total', 
                                                       'total_abs_delta', 'avg_delta'])
                writer.writeheader()
                writer.writerows(rows)
        
        self.generated_files.append(filepath)
        logger.info(f"Generated trends CSV: {filepath}")
        return filepath
    
    def _generate_json_summary(self, results: List[ComparisonResult]) -> Path:
        """Generate JSON summary for programmatic access."""
        filepath = self.output_dir / "comparison_summary.json"
        
        summary = {
            'generated_at': datetime.now().isoformat(),
            'total_comparisons': len(results),
            'results': []
        }
        
        for r in results:
            # Convert dataclass to dict, handling nested structures
            result_dict = {
                'table_pair': r.table_pair,
                'legacy_table': r.legacy_table,
                'newsys_table': r.newsys_table,
                'row_counts': {
                    'legacy': r.legacy_row_count,
                    'newsys': r.newsys_row_count,
                    'diff': r.row_count_diff,
                    'diff_pct': r.row_count_diff_pct
                },
                'key_coverage': {
                    'only_legacy': r.keys_only_in_legacy,
                    'only_newsys': r.keys_only_in_newsys,
                    'in_both': r.keys_in_both,
                    'duplicates_legacy': r.duplicate_keys_legacy,
                    'duplicates_newsys': r.duplicate_keys_newsys
                },
                'field_mismatches': r.field_mismatch_rates,
                'payments': {
                    'legacy_total': r.total_payment_legacy,
                    'newsys_total': r.total_payment_newsys,
                    'delta': r.total_payment_delta,
                    'distribution': r.payment_delta_distribution
                },
                'trends_by_year': r.trends_by_year,
                'type_mismatches': r.type_mismatches,
                'errors': r.errors
            }
            summary['results'].append(result_dict)
        
        with open(filepath, 'w') as f:
            json.dump(summary, f, indent=2, default=str)
        
        self.generated_files.append(filepath)
        logger.info(f"Generated JSON summary: {filepath}")
        return filepath
    
    def _generate_markdown_report(self, results: List[ComparisonResult],
                                  profiling_data: Optional[Dict] = None) -> Path:
        """Generate comprehensive markdown report."""
        filepath = self.output_dir / "report.md"
        
        lines = [
            "# Claims System Comparison Report",
            "",
            f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## Executive Summary",
            "",
        ]
        
        # Summary statistics
        total_row_diff = sum(r.row_count_diff for r in results)
        total_keys_only_legacy = sum(r.keys_only_in_legacy for r in results)
        total_keys_only_newsys = sum(r.keys_only_in_newsys for r in results)
        total_payment_delta = sum(r.total_payment_delta for r in results if r.total_payment_delta)
        comparisons_with_errors = sum(1 for r in results if r.errors)
        
        lines.extend([
            f"- **Tables Compared:** {len(results)}",
            f"- **Total Row Count Difference:** {total_row_diff:,}",
            f"- **Records Only in Legacy:** {total_keys_only_legacy:,}",
            f"- **Records Only in New System:** {total_keys_only_newsys:,}",
            f"- **Total Payment Delta:** ${total_payment_delta:,.2f}",
            f"- **Comparisons with Errors:** {comparisons_with_errors}",
            "",
        ])
        
        # Overall assessment
        lines.extend([
            "### Assessment",
            "",
        ])
        
        if total_keys_only_newsys > 0:
            lines.append(f"⚠️ **New records detected:** {total_keys_only_newsys:,} records exist in the new system but not in legacy. "
                        "This could indicate duplicate creation or legitimate new data.")
        
        if total_keys_only_legacy > 0:
            lines.append(f"⚠️ **Missing records:** {total_keys_only_legacy:,} records from legacy are missing in the new system. "
                        "This requires investigation to determine if data loss occurred.")
        
        if abs(total_payment_delta) > 100:
            lines.append(f"⚠️ **Payment discrepancy:** Total payment difference of ${total_payment_delta:,.2f} detected. "
                        "Review top differences for potential billing accuracy issues.")
        
        lines.append("")
        
        # Detailed results per comparison
        lines.extend([
            "## Detailed Results",
            "",
        ])
        
        for r in results:
            lines.extend(self._format_result_section(r))
        
        # Type mismatch analysis
        lines.extend([
            "## Schema and Type Analysis",
            "",
        ])
        
        all_mismatches = []
        for r in results:
            for m in r.type_mismatches:
                m['table_pair'] = r.table_pair
                all_mismatches.append(m)
        
        if all_mismatches:
            lines.extend([
                "### Type Mismatches Detected",
                "",
                "The following columns have different data types between systems:",
                "",
                "| Table | Column | Legacy Type | New System Type |",
                "|-------|--------|-------------|-----------------|",
            ])
            
            for m in all_mismatches:
                lines.append(f"| {m['table_pair']} | {m['column']} | {m['type_legacy']} | {m['type_newsys']} |")
            
            lines.extend([
                "",
                "**Impact:** Type mismatches can cause comparison failures, data truncation, or precision loss. "
                "Review columns with INTEGER vs VARCHAR mismatches for potential ID formatting issues.",
                "",
            ])
        else:
            lines.append("No type mismatches detected between systems.")
            lines.append("")
        
        # Likely causes and recommendations
        lines.extend([
            "## Likely Causes of Discrepancies",
            "",
            "Based on the analysis, the following issues may be contributing to differences:",
            "",
        ])
        
        causes = self._identify_likely_causes(results)
        for cause, details in causes.items():
            lines.append(f"### {cause}")
            lines.append("")
            lines.append(details['description'])
            lines.append("")
            if details.get('evidence'):
                lines.append("**Evidence:**")
                for e in details['evidence']:
                    lines.append(f"- {e}")
                lines.append("")
            if details.get('recommendation'):
                lines.append(f"**Recommendation:** {details['recommendation']}")
                lines.append("")
        
        # Appendix
        lines.extend([
            "## Appendix",
            "",
            "### Files Generated",
            "",
        ])
        
        for f in self.generated_files:
            lines.append(f"- `{f.name}`: {self._describe_file(f.name)}")
        
        lines.extend([
            "",
            "### Methodology",
            "",
            "This comparison uses the following approach:",
            "",
            "1. **Key-based matching:** Records are matched using unique identifiers (DESYNPUF_ID for beneficiaries, CLM_ID for claims)",
            "2. **Field-level comparison:** All common columns are compared after type normalization",
            "3. **Payment aggregation:** Line-level payment amounts are summed for total claim value comparison",
            "4. **Trend analysis:** Differences are analyzed by claim year to identify temporal patterns",
            "",
        ])
        
        with open(filepath, 'w') as f:
            f.write('\n'.join(lines))
        
        self.generated_files.append(filepath)
        logger.info(f"Generated markdown report: {filepath}")
        return filepath
    
    def _format_result_section(self, r: ComparisonResult) -> List[str]:
        """Format a single comparison result as markdown."""
        lines = [
            f"### {r.table_pair}",
            "",
            f"**Legacy Table:** `{r.legacy_table}`  ",
            f"**New System Table:** `{r.newsys_table}`",
            "",
            "#### Row Counts",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Legacy Rows | {r.legacy_row_count:,} |",
            f"| New System Rows | {r.newsys_row_count:,} |",
            f"| Difference | {r.row_count_diff:,} ({r.row_count_diff_pct:+.2f}%) |",
            "",
            "#### Key Coverage",
            "",
            f"| Metric | Count |",
            f"|--------|-------|",
            f"| Keys in Both Systems | {r.keys_in_both:,} |",
            f"| Keys Only in Legacy | {r.keys_only_in_legacy:,} |",
            f"| Keys Only in New System | {r.keys_only_in_newsys:,} |",
            f"| Duplicate Keys (Legacy) | {r.duplicate_keys_legacy:,} |",
            f"| Duplicate Keys (New System) | {r.duplicate_keys_newsys:,} |",
            "",
        ]
        
        # Field mismatches (top 10)
        if r.field_mismatch_rates:
            lines.extend([
                "#### Top Field Mismatches",
                "",
                "| Column | Mismatch Rate | Severity |",
                "|--------|---------------|----------|",
            ])
            
            sorted_mismatches = sorted(r.field_mismatch_rates.items(), key=lambda x: -x[1])[:10]
            for col, rate in sorted_mismatches:
                severity = self._classify_severity(rate)
                lines.append(f"| {col} | {rate:.2f}% | {severity} |")
            
            lines.append("")
        
        # Payment analysis (for carrier tables)
        if r.total_payment_legacy > 0 or r.total_payment_newsys > 0:
            lines.extend([
                "#### Payment Analysis",
                "",
                f"| Metric | Value |",
                f"|--------|-------|",
                f"| Legacy Total | ${r.total_payment_legacy:,.2f} |",
                f"| New System Total | ${r.total_payment_newsys:,.2f} |",
                f"| Delta | ${r.total_payment_delta:,.2f} |",
                "",
            ])
            
            if r.payment_delta_distribution:
                lines.extend([
                    "**Delta Distribution:**",
                    "",
                ])
                for bucket, count in sorted(r.payment_delta_distribution.items()):
                    lines.append(f"- {bucket}: {count:,} claims")
                lines.append("")
        
        # Trends by year
        if r.trends_by_year:
            lines.extend([
                "#### Trends by Year",
                "",
                "| Year | Claims | Legacy Total | New System Total | Avg Delta |",
                "|------|--------|--------------|------------------|-----------|",
            ])
            
            for year, data in sorted(r.trends_by_year.items()):
                lines.append(
                    f"| {year} | {data['claim_count']:,} | ${data['legacy_total']:,.0f} | "
                    f"${data['newsys_total']:,.0f} | ${data['avg_delta']:,.2f} |"
                )
            
            lines.append("")
        
        # Errors
        if r.errors:
            lines.extend([
                "#### ⚠️ Errors",
                "",
            ])
            for error in r.errors:
                lines.append(f"- {error}")
            lines.append("")
        
        lines.append("---")
        lines.append("")
        
        return lines
    
    def _identify_likely_causes(self, results: List[ComparisonResult]) -> Dict[str, Dict[str, Any]]:
        """Identify likely causes of discrepancies based on patterns."""
        causes = {}
        
        # Check for row count differences
        total_extra_newsys = sum(r.keys_only_in_newsys for r in results)
        total_missing_newsys = sum(r.keys_only_in_legacy for r in results)
        
        if total_extra_newsys > 0:
            causes['Duplicate Record Creation'] = {
                'description': 'The new system contains records not present in legacy, suggesting potential duplicate creation during migration or processing differences.',
                'evidence': [
                    f"{total_extra_newsys:,} records exist only in new system",
                ],
                'recommendation': 'Investigate whether these are legitimate new records or duplicates created by the migration process.'
            }
        
        if total_missing_newsys > 0:
            causes['Missing Records'] = {
                'description': 'Some legacy records are not present in the new system, indicating potential data loss or filtering differences.',
                'evidence': [
                    f"{total_missing_newsys:,} records exist only in legacy",
                ],
                'recommendation': 'Review the migration process to identify why these records were not transferred. Check for data quality filters that may have excluded records.'
            }
        
        # Check for type mismatches
        all_type_mismatches = []
        for r in results:
            all_type_mismatches.extend(r.type_mismatches)
        
        if all_type_mismatches:
            int_to_str = [m for m in all_type_mismatches if 'INT' in m['type_legacy'] and 'VARCHAR' in m['type_newsys']]
            if int_to_str:
                causes['Type Drift (Integer to String)'] = {
                    'description': 'Some columns changed from integer to string type, which may cause comparison issues and indicates schema evolution.',
                    'evidence': [f"{m['column']} changed from {m['type_legacy']} to {m['type_newsys']}" for m in int_to_str[:5]],
                    'recommendation': 'Ensure consistent type handling in the new system. Consider if ID columns need to preserve leading zeros or special formatting.'
                }
        
        # Check for payment discrepancies
        total_payment_delta = sum(r.total_payment_delta for r in results if r.total_payment_delta)
        if abs(total_payment_delta) > 100:
            causes['Payment Calculation Differences'] = {
                'description': 'Significant payment amount differences between systems suggest different calculation logic or rounding approaches.',
                'evidence': [
                    f"Total payment difference: ${total_payment_delta:,.2f}",
                ],
                'recommendation': 'Review payment calculation logic in both systems. Check for rounding differences, fee schedule updates, or adjustment application order.'
            }
        
        # Check field mismatch patterns
        high_mismatch_fields = []
        for r in results:
            for col, rate in r.field_mismatch_rates.items():
                if rate > 5.0:  # More than 5% mismatch
                    high_mismatch_fields.append((r.table_pair, col, rate))
        
        if high_mismatch_fields:
            causes['High Field-Level Discrepancies'] = {
                'description': 'Several fields show high mismatch rates, indicating systematic differences in how data is captured or transformed.',
                'evidence': [f"{tp}.{col}: {rate:.1f}% mismatch" for tp, col, rate in high_mismatch_fields[:5]],
                'recommendation': 'Investigate the specific fields with high mismatch rates. Look for formatting differences, encoding issues, or business logic changes.'
            }
        
        if not causes:
            causes['Systems Appear Aligned'] = {
                'description': 'No major discrepancies were identified. Minor differences are within expected tolerances.',
                'evidence': ['All comparisons completed without critical issues'],
                'recommendation': 'Continue monitoring after go-live to catch any issues not apparent in sample data.'
            }
        
        return causes
    
    def _describe_file(self, filename: str) -> str:
        """Get description for a generated file."""
        descriptions = {
            'metrics.csv': 'High-level comparison metrics for each table pair',
            'field_mismatch_rates.csv': 'Per-column mismatch rates sorted by severity',
            'top_diffs_claims.csv': 'Records with largest value differences',
            'trends_by_year.csv': 'Yearly trend analysis of differences',
            'comparison_summary.json': 'Complete results in JSON format',
            'report.md': 'Human-readable analysis report'
        }
        return descriptions.get(filename, 'Comparison output file')


def create_report_generator(config: Optional[Config] = None,
                           output_dir: Optional[Path] = None) -> ReportGenerator:
    """Factory function to create a report generator."""
    config = config or get_config()
    output_dir = output_dir or config.output_dir or Path('outputs')
    return ReportGenerator(config, output_dir)
