"""
Data ingestion module for claims comparison tool.

Handles loading data from CSV files into DuckDB with memory-efficient streaming.
"""

import duckdb
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
import json

from .config import Config, get_config

logger = logging.getLogger(__name__)


class DataIngester:
    """Handles loading data into DuckDB from CSV files."""
    
    def __init__(self, config: Config, db_path: Optional[Path] = None):
        """
        Initialize the ingester.
        
        Args:
            config: Configuration object
            db_path: Path to DuckDB database file (None for in-memory)
        """
        self.config = config
        self.db_path = db_path or config.db_path
        self.conn = None
        
    def connect(self) -> duckdb.DuckDBPyConnection:
        """Establish database connection."""
        if self.conn is None:
            if self.db_path:
                logger.info(f"Connecting to DuckDB at {self.db_path}")
                self.conn = duckdb.connect(str(self.db_path))
            else:
                logger.info("Creating in-memory DuckDB database")
                self.conn = duckdb.connect()
            
            # Configure for memory efficiency with large files
            self.conn.execute("SET memory_limit='2GB'")
            self.conn.execute("SET threads=4")
            
        return self.conn
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None
    
    def _get_file_row_count(self, filepath: Path) -> int:
        """Get row count from a CSV file using DuckDB (memory efficient)."""
        conn = self.connect()
        result = conn.execute(f"""
            SELECT COUNT(*) FROM read_csv_auto('{filepath}')
        """).fetchone()
        return result[0] if result else 0
    
    def _file_exists_and_valid(self, filepath: Path) -> bool:
        """Check if file exists and has content."""
        if not filepath.exists():
            logger.warning(f"File not found: {filepath}")
            return False
        if filepath.stat().st_size == 0:
            logger.warning(f"File is empty: {filepath}")
            return False
        return True
    
    def ingest_beneficiary_files(self, years: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Ingest beneficiary summary files into DuckDB.
        
        Creates tables: beneficiary_legacy_{year}, beneficiary_newsys_{year}
        
        Args:
            years: List of years to process (default: from config)
            
        Returns:
            Dictionary with ingestion statistics
        """
        years = years or self.config.comparison.years
        conn = self.connect()
        stats = {'legacy': {}, 'newsys': {}, 'errors': []}
        
        for year in years:
            legacy_file, newsys_file = self.config.get_beneficiary_files(year)
            
            # Ingest legacy file
            if self._file_exists_and_valid(legacy_file):
                try:
                    table_name = f"beneficiary_legacy_{year}"
                    sample_clause = ""
                    if self.config.comparison.sample_size:
                        sample_clause = f"USING SAMPLE {self.config.comparison.sample_size}"
                    
                    conn.execute(f"""
                        CREATE OR REPLACE TABLE {table_name} AS
                        SELECT * FROM read_csv_auto('{legacy_file}', 
                            header=true, 
                            all_varchar=false,
                            ignore_errors=false)
                        {sample_clause}
                    """)
                    
                    row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                    stats['legacy'][year] = {'rows': row_count, 'file': str(legacy_file)}
                    logger.info(f"Loaded {row_count} rows into {table_name}")
                    
                except Exception as e:
                    error_msg = f"Error loading {legacy_file}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
            
            # Ingest newsys file
            if self._file_exists_and_valid(newsys_file):
                try:
                    table_name = f"beneficiary_newsys_{year}"
                    sample_clause = ""
                    if self.config.comparison.sample_size:
                        sample_clause = f"USING SAMPLE {self.config.comparison.sample_size}"
                    
                    conn.execute(f"""
                        CREATE OR REPLACE TABLE {table_name} AS
                        SELECT * FROM read_csv_auto('{newsys_file}',
                            header=true,
                            all_varchar=false,
                            ignore_errors=false)
                        {sample_clause}
                    """)
                    
                    row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                    stats['newsys'][year] = {'rows': row_count, 'file': str(newsys_file)}
                    logger.info(f"Loaded {row_count} rows into {table_name}")
                    
                except Exception as e:
                    error_msg = f"Error loading {newsys_file}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
        
        return stats
    
    def ingest_carrier_files(self, samples: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Ingest carrier claims files into DuckDB.
        
        Creates tables: carrier_legacy_{sample}, carrier_newsys_{sample}
        
        Args:
            samples: List of sample identifiers (default: from config)
            
        Returns:
            Dictionary with ingestion statistics
        """
        samples = samples or self.config.comparison.samples
        conn = self.connect()
        stats = {'legacy': {}, 'newsys': {}, 'errors': []}
        
        for sample in samples:
            legacy_file, newsys_file = self.config.get_carrier_files(sample)
            
            # Ingest legacy file
            if self._file_exists_and_valid(legacy_file):
                try:
                    table_name = f"carrier_legacy_{sample.lower()}"
                    sample_clause = ""
                    if self.config.comparison.sample_size:
                        sample_clause = f"USING SAMPLE {self.config.comparison.sample_size}"
                    
                    # Use streaming for large files - read directly without loading all into RAM
                    conn.execute(f"""
                        CREATE OR REPLACE TABLE {table_name} AS
                        SELECT * FROM read_csv_auto('{legacy_file}',
                            header=true,
                            all_varchar=false,
                            ignore_errors=true,
                            sample_size=-1)
                        {sample_clause}
                    """)
                    
                    row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                    stats['legacy'][sample] = {'rows': row_count, 'file': str(legacy_file)}
                    logger.info(f"Loaded {row_count} rows into {table_name}")
                    
                except Exception as e:
                    error_msg = f"Error loading {legacy_file}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
            
            # Ingest newsys file
            if self._file_exists_and_valid(newsys_file):
                try:
                    table_name = f"carrier_newsys_{sample.lower()}"
                    sample_clause = ""
                    if self.config.comparison.sample_size:
                        sample_clause = f"USING SAMPLE {self.config.comparison.sample_size}"
                    
                    conn.execute(f"""
                        CREATE OR REPLACE TABLE {table_name} AS
                        SELECT * FROM read_csv_auto('{newsys_file}',
                            header=true,
                            all_varchar=false,
                            ignore_errors=true,
                            sample_size=-1)
                        {sample_clause}
                    """)
                    
                    row_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                    stats['newsys'][sample] = {'rows': row_count, 'file': str(newsys_file)}
                    logger.info(f"Loaded {row_count} rows into {table_name}")
                    
                except Exception as e:
                    error_msg = f"Error loading {newsys_file}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
        
        return stats
    
    def load_profiling_data(self, samples: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Load pre-computed profiling data from JSON files.
        
        Args:
            samples: List of sample identifiers (default: from config)
            
        Returns:
            Dictionary with profiling data for legacy and newsys
        """
        samples = samples or self.config.comparison.samples
        profiling_data = {'legacy': {}, 'newsys': {}}
        
        for sample in samples:
            files = self.config.get_profiling_files(sample)
            
            # Load legacy summary
            if files['legacy_summary'].exists():
                try:
                    with open(files['legacy_summary'], 'r') as f:
                        profiling_data['legacy'][sample] = json.load(f)
                    logger.info(f"Loaded legacy profiling for sample {sample}")
                except Exception as e:
                    logger.warning(f"Could not load legacy profiling for {sample}: {e}")
            
            # Load newsys summary
            if files['newsys_summary'].exists():
                try:
                    with open(files['newsys_summary'], 'r') as f:
                        profiling_data['newsys'][sample] = json.load(f)
                    logger.info(f"Loaded newsys profiling for sample {sample}")
                except Exception as e:
                    logger.warning(f"Could not load newsys profiling for {sample}: {e}")
        
        return profiling_data
    
    def get_table_schema(self, table_name: str) -> List[Dict[str, str]]:
        """Get schema information for a table."""
        conn = self.connect()
        try:
            result = conn.execute(f"DESCRIBE {table_name}").fetchall()
            return [{'column_name': row[0], 'column_type': row[1], 'null': row[2]} for row in result]
        except Exception as e:
            logger.error(f"Error getting schema for {table_name}: {e}")
            return []
    
    def list_tables(self) -> List[str]:
        """List all tables in the database."""
        conn = self.connect()
        result = conn.execute("SHOW TABLES").fetchall()
        return [row[0] for row in result]
    
    def ingest_all(self) -> Dict[str, Any]:
        """
        Run full ingestion for all files.
        
        Returns:
            Combined statistics from all ingestion operations
        """
        logger.info("Starting full data ingestion")
        
        stats = {
            'beneficiary': self.ingest_beneficiary_files(),
            'carrier': self.ingest_carrier_files(),
            'profiling': self.load_profiling_data(),
            'tables': self.list_tables()
        }
        
        logger.info(f"Ingestion complete. Tables created: {stats['tables']}")
        return stats


def create_ingester(config: Optional[Config] = None, db_path: Optional[Path] = None) -> DataIngester:
    """Factory function to create an ingester with proper configuration."""
    config = config or get_config()
    return DataIngester(config, db_path)
