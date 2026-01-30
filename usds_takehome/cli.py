"""
Command Line Interface for claims comparison tool.

Main entry point for running comparisons.
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional
import time

from .config import Config, get_config
from .ingest import DataIngester, create_ingester
from .compare import DataComparator, create_comparator
from .report import ReportGenerator, create_report_generator

# Configure root logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Claims Processing System Comparison Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full comparison with default settings
  python -m src.cli run --legacy-dir ./data --newsys-dir ./data --out ./outputs

  # Run with debug sampling (faster for testing)
  python -m src.cli run --legacy-dir ./data --newsys-dir ./data --out ./outputs --sample 10000

  # Specify custom database location
  python -m src.cli run --legacy-dir ./data --newsys-dir ./data --out ./outputs --db ./outputs/claims.duckdb
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Run command
    run_parser = subparsers.add_parser('run', help='Run full comparison')
    run_parser.add_argument(
        '--legacy-dir', '-l',
        type=Path,
        required=True,
        help='Directory containing legacy system files'
    )
    run_parser.add_argument(
        '--newsys-dir', '-n',
        type=Path,
        required=True,
        help='Directory containing new system files'
    )
    run_parser.add_argument(
        '--out', '-o',
        type=Path,
        default=Path('outputs'),
        help='Output directory for reports (default: outputs/)'
    )
    run_parser.add_argument(
        '--db',
        type=Path,
        default=None,
        help='DuckDB database path (default: in-memory)'
    )
    run_parser.add_argument(
        '--sample',
        type=int,
        default=None,
        help='Sample size for debugging (processes only N rows per file)'
    )
    run_parser.add_argument(
        '--years',
        type=str,
        nargs='+',
        default=['2008', '2009', '2010'],
        help='Years to process for beneficiary files'
    )
    run_parser.add_argument(
        '--samples',
        type=str,
        nargs='+',
        default=['1A', '1B'],
        help='Sample identifiers for carrier files'
    )
    run_parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    run_parser.add_argument(
        '--skip-beneficiary',
        action='store_true',
        help='Skip beneficiary file comparison'
    )
    run_parser.add_argument(
        '--skip-carrier',
        action='store_true',
        help='Skip carrier claims file comparison'
    )
    
    # Ingest-only command
    ingest_parser = subparsers.add_parser('ingest', help='Run ingestion only (no comparison)')
    ingest_parser.add_argument('--legacy-dir', '-l', type=Path, required=True)
    ingest_parser.add_argument('--newsys-dir', '-n', type=Path, required=True)
    ingest_parser.add_argument('--db', type=Path, required=True)
    ingest_parser.add_argument('--sample', type=int, default=None)
    ingest_parser.add_argument('--verbose', '-v', action='store_true')
    
    return parser.parse_args()


def validate_directories(legacy_dir: Path, newsys_dir: Path) -> bool:
    """Validate that required directories exist and contain expected files."""
    errors = []
    
    if not legacy_dir.exists():
        errors.append(f"Legacy directory does not exist: {legacy_dir}")
    elif not legacy_dir.is_dir():
        errors.append(f"Legacy path is not a directory: {legacy_dir}")
    
    if not newsys_dir.exists():
        errors.append(f"New system directory does not exist: {newsys_dir}")
    elif not newsys_dir.is_dir():
        errors.append(f"New system path is not a directory: {newsys_dir}")
    
    if errors:
        for error in errors:
            logger.error(error)
        return False
    
    # Check for expected files
    expected_patterns = [
        'DE1_0_*_Beneficiary_Summary_File_Sample_1.csv',
        'DE1_0_*_Beneficiary_Summary_File_Sample_1_NEWSYSTEM.csv',
        'DE1_0_2008_to_2010_Carrier_Claims_Sample_*.csv',
    ]
    
    legacy_files = list(legacy_dir.glob('*.csv'))
    newsys_files = list(newsys_dir.glob('*NEWSYSTEM*.csv'))
    
    if not legacy_files:
        logger.warning(f"No CSV files found in legacy directory: {legacy_dir}")
    
    if not newsys_files:
        logger.warning(f"No NEWSYSTEM CSV files found in: {newsys_dir}")
    
    logger.info(f"Found {len(legacy_files)} CSV files in legacy directory")
    logger.info(f"Found {len(newsys_files)} NEWSYSTEM files")
    
    return True


def run_comparison(args: argparse.Namespace) -> int:
    """Run the full comparison pipeline."""
    start_time = time.time()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    logger.info("=" * 60)
    logger.info("Claims Processing System Comparison Tool")
    logger.info("=" * 60)
    
    # Validate inputs
    if not validate_directories(args.legacy_dir, args.newsys_dir):
        return 1
    
    # Create output directory
    args.out.mkdir(parents=True, exist_ok=True)
    
    # Set up file logging
    file_handler = logging.FileHandler(args.out / 'comparison.log')
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logging.getLogger().addHandler(file_handler)
    
    # Initialize configuration
    config = get_config()
    config.legacy_dir = args.legacy_dir
    config.newsys_dir = args.newsys_dir
    config.output_dir = args.out
    config.db_path = args.db
    config.comparison.sample_size = args.sample
    config.comparison.years = args.years
    config.comparison.samples = args.samples
    
    logger.info(f"Configuration:")
    logger.info(f"  Legacy directory: {config.legacy_dir}")
    logger.info(f"  New system directory: {config.newsys_dir}")
    logger.info(f"  Output directory: {config.output_dir}")
    logger.info(f"  Database: {config.db_path or 'in-memory'}")
    logger.info(f"  Sample size: {config.comparison.sample_size or 'full data'}")
    logger.info(f"  Years: {config.comparison.years}")
    logger.info(f"  Samples: {config.comparison.samples}")
    
    try:
        # Phase 1: Data Ingestion
        logger.info("")
        logger.info("Phase 1: Data Ingestion")
        logger.info("-" * 40)
        
        ingester = create_ingester(config, args.db)
        
        ingest_stats = {}
        if not args.skip_beneficiary:
            logger.info("Ingesting beneficiary summary files...")
            ingest_stats['beneficiary'] = ingester.ingest_beneficiary_files()
        
        if not args.skip_carrier:
            logger.info("Ingesting carrier claims files...")
            ingest_stats['carrier'] = ingester.ingest_carrier_files()
        
        # Load profiling data if available
        profiling_data = ingester.load_profiling_data()
        
        logger.info(f"Ingestion complete. Tables: {ingester.list_tables()}")
        
        # Phase 2: Comparison
        logger.info("")
        logger.info("Phase 2: Data Comparison")
        logger.info("-" * 40)
        
        comparator = create_comparator(ingester.conn, config)
        
        # Compare beneficiary tables
        if not args.skip_beneficiary:
            for year in config.comparison.years:
                logger.info(f"Comparing beneficiary data for {year}...")
                comparator.compare_beneficiary_tables(year)
        
        # Compare carrier tables
        if not args.skip_carrier:
            for sample in config.comparison.samples:
                logger.info(f"Comparing carrier claims for sample {sample}...")
                comparator.compare_carrier_tables(sample)
        
        results = comparator.get_all_results()
        logger.info(f"Completed {len(results)} comparisons")
        
        # Phase 3: Report Generation
        logger.info("")
        logger.info("Phase 3: Report Generation")
        logger.info("-" * 40)
        
        reporter = create_report_generator(config, args.out)
        reports = reporter.generate_all_reports(results, profiling_data)
        
        logger.info(f"Generated reports:")
        for name, path in reports.items():
            logger.info(f"  {name}: {path}")
        
        # Summary
        elapsed = time.time() - start_time
        logger.info("")
        logger.info("=" * 60)
        logger.info("Comparison Complete")
        logger.info("=" * 60)
        logger.info(f"Total time: {elapsed:.1f} seconds")
        logger.info(f"Results saved to: {args.out}")
        
        # Print key findings
        summary = comparator.get_summary()
        logger.info("")
        logger.info("Key Findings:")
        logger.info(f"  Total row difference: {summary['total_row_diff']:,}")
        logger.info(f"  Records only in legacy: {summary['total_keys_only_legacy']:,}")
        logger.info(f"  Records only in new system: {summary['total_keys_only_newsys']:,}")
        
        if summary['comparisons_with_errors'] > 0:
            logger.warning(f"  Comparisons with errors: {summary['comparisons_with_errors']}")
        
        # Clean up
        ingester.close()
        
        return 0
        
    except Exception as e:
        logger.error(f"Comparison failed: {e}", exc_info=True)
        return 1


def run_ingest_only(args: argparse.Namespace) -> int:
    """Run ingestion only (for debugging or pre-loading)."""
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if not validate_directories(args.legacy_dir, args.newsys_dir):
        return 1
    
    config = get_config()
    config.legacy_dir = args.legacy_dir
    config.newsys_dir = args.newsys_dir
    config.db_path = args.db
    config.comparison.sample_size = args.sample
    
    try:
        ingester = create_ingester(config, args.db)
        stats = ingester.ingest_all()
        
        logger.info("Ingestion complete")
        logger.info(f"Tables created: {stats['tables']}")
        
        ingester.close()
        return 0
        
    except Exception as e:
        logger.error(f"Ingestion failed: {e}", exc_info=True)
        return 1


def main():
    """Main entry point."""
    args = parse_args()
    
    if args.command == 'run':
        sys.exit(run_comparison(args))
    elif args.command == 'ingest':
        sys.exit(run_ingest_only(args))
    else:
        # Default to run if no command specified
        print("Usage: python -m src.cli <command> [options]")
        print("Commands: run, ingest")
        print("Run 'python -m src.cli run --help' for more information")
        sys.exit(1)


if __name__ == '__main__':
    main()
