"""
Unit tests for claims comparison tool.
"""

import pytest
import duckdb
from pathlib import Path
import tempfile
import csv

# Import modules to test
from src.config import Config, get_config, ColumnConfig, ComparisonConfig
from src.compare import DataComparator, ComparisonResult, create_comparator
from src.normalize import DataNormalizer, create_normalizer


class TestConfig:
    """Tests for configuration module."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = get_config()
        
        assert config.comparison.years == ["2008", "2009", "2010"]
        assert config.comparison.samples == ["1A", "1B"]
        assert config.comparison.numeric_tolerance == 0.01
        assert config.columns.beneficiary_key == ["DESYNPUF_ID"]
        assert config.columns.carrier_key == ["CLM_ID"]
    
    def test_file_patterns(self):
        """Test file pattern generation."""
        config = get_config()
        
        pattern = config.file_patterns.beneficiary_pattern.format(year="2008")
        assert pattern == "DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv"
        
        pattern = config.file_patterns.carrier_pattern.format(sample="1A")
        assert pattern == "DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.csv"
    
    def test_config_validation_missing_dir(self):
        """Test validation with missing directories."""
        config = get_config()
        config.legacy_dir = Path("/nonexistent/path")
        
        assert config.validate() is False


class TestDataNormalizer:
    """Tests for data normalization."""
    
    @pytest.fixture
    def db_conn(self):
        """Create test database connection."""
        conn = duckdb.connect()
        yield conn
        conn.close()
    
    @pytest.fixture
    def sample_tables(self, db_conn):
        """Create sample tables for testing."""
        # Create legacy table
        db_conn.execute("""
            CREATE TABLE test_legacy (
                id INTEGER PRIMARY KEY,
                name VARCHAR,
                amount DOUBLE,
                code INTEGER
            )
        """)
        db_conn.execute("""
            INSERT INTO test_legacy VALUES 
            (1, 'John', 100.50, 123),
            (2, 'Jane', 200.75, 456),
            (3, 'Bob', 300.00, 789)
        """)
        
        # Create newsys table with type difference
        db_conn.execute("""
            CREATE TABLE test_newsys (
                id INTEGER PRIMARY KEY,
                name VARCHAR,
                amount DOUBLE,
                code VARCHAR
            )
        """)
        db_conn.execute("""
            INSERT INTO test_newsys VALUES 
            (1, 'John', 100.50, '123'),
            (2, 'Jane', 200.75, '456'),
            (4, 'Alice', 400.00, '999')
        """)
        
        return db_conn
    
    def test_find_common_columns(self, sample_tables):
        """Test finding common columns between tables."""
        config = get_config()
        normalizer = DataNormalizer(sample_tables, config)
        
        common = normalizer.find_common_columns('test_legacy', 'test_newsys')
        
        assert 'id' in common
        assert 'name' in common
        assert 'amount' in common
        assert 'code' in common
    
    def test_detect_type_mismatches(self, sample_tables):
        """Test detecting type mismatches."""
        config = get_config()
        normalizer = DataNormalizer(sample_tables, config)
        
        mismatches = normalizer.detect_type_mismatches('test_legacy', 'test_newsys')
        
        # Should detect code column type difference (INTEGER vs VARCHAR)
        code_mismatch = next((m for m in mismatches if m['column'] == 'code'), None)
        assert code_mismatch is not None
        assert 'INTEGER' in code_mismatch['type_legacy']
        assert 'VARCHAR' in code_mismatch['type_newsys']
    
    def test_normalize_type_name(self, sample_tables):
        """Test type name normalization."""
        config = get_config()
        normalizer = DataNormalizer(sample_tables, config)
        
        assert normalizer._normalize_type_name('INTEGER') == 'INTEGER'
        assert normalizer._normalize_type_name('BIGINT') == 'INTEGER'
        assert normalizer._normalize_type_name('VARCHAR') == 'STRING'
        assert normalizer._normalize_type_name('DOUBLE') == 'FLOAT'


class TestDataComparator:
    """Tests for data comparison logic."""
    
    @pytest.fixture
    def db_conn(self):
        """Create test database connection."""
        conn = duckdb.connect()
        yield conn
        conn.close()
    
    @pytest.fixture
    def beneficiary_tables(self, db_conn):
        """Create sample beneficiary tables."""
        # Legacy beneficiary table
        db_conn.execute("""
            CREATE TABLE beneficiary_legacy_test (
                DESYNPUF_ID VARCHAR PRIMARY KEY,
                BENE_BIRTH_DT INTEGER,
                BENE_SEX_IDENT_CD INTEGER,
                MEDREIMB_IP DOUBLE,
                MEDREIMB_OP DOUBLE,
                MEDREIMB_CAR DOUBLE
            )
        """)
        db_conn.execute("""
            INSERT INTO beneficiary_legacy_test VALUES 
            ('ID001', 19500101, 1, 1000.00, 500.00, 250.00),
            ('ID002', 19600202, 2, 2000.00, 750.00, 300.00),
            ('ID003', 19700303, 1, 0.00, 0.00, 0.00)
        """)
        
        # Newsys beneficiary table (with differences)
        db_conn.execute("""
            CREATE TABLE beneficiary_newsys_test (
                DESYNPUF_ID VARCHAR PRIMARY KEY,
                BENE_BIRTH_DT INTEGER,
                BENE_SEX_IDENT_CD INTEGER,
                MEDREIMB_IP DOUBLE,
                MEDREIMB_OP DOUBLE,
                MEDREIMB_CAR DOUBLE
            )
        """)
        db_conn.execute("""
            INSERT INTO beneficiary_newsys_test VALUES 
            ('ID001', 19500101, 1, 1000.00, 500.00, 250.00),
            ('ID002', 19600202, 2, 2100.00, 750.00, 300.00),
            ('ID004', 19800404, 2, 500.00, 200.00, 100.00)
        """)
        
        return db_conn
    
    @pytest.fixture
    def carrier_tables(self, db_conn):
        """Create sample carrier claims tables."""
        # Legacy carrier table
        db_conn.execute("""
            CREATE TABLE carrier_legacy_test (
                CLM_ID BIGINT PRIMARY KEY,
                DESYNPUF_ID VARCHAR,
                CLM_FROM_DT INTEGER,
                CLM_THRU_DT INTEGER,
                LINE_NCH_PMT_AMT_1 DOUBLE,
                LINE_NCH_PMT_AMT_2 DOUBLE,
                LINE_NCH_PMT_AMT_3 DOUBLE
            )
        """)
        db_conn.execute("""
            INSERT INTO carrier_legacy_test VALUES 
            (100001, 'ID001', 20080115, 20080115, 50.0, 30.0, 0.0),
            (100002, 'ID002', 20090220, 20090220, 100.0, 50.0, 25.0),
            (100003, 'ID003', 20100310, 20100310, 75.0, 0.0, 0.0)
        """)
        
        # Newsys carrier table (with differences)
        db_conn.execute("""
            CREATE TABLE carrier_newsys_test (
                CLM_ID VARCHAR,
                DESYNPUF_ID VARCHAR,
                CLM_FROM_DT INTEGER,
                CLM_THRU_DT INTEGER,
                LINE_NCH_PMT_AMT_1 DOUBLE,
                LINE_NCH_PMT_AMT_2 DOUBLE,
                LINE_NCH_PMT_AMT_3 DOUBLE
            )
        """)
        db_conn.execute("""
            INSERT INTO carrier_newsys_test VALUES 
            ('100001', 'ID001', 20080115, 20080115, 50.0, 30.0, 0.0),
            ('100002', 'ID002', 20090220, 20090220, 110.0, 50.0, 25.0),
            ('100004', 'ID004', 20100505, 20100505, 200.0, 100.0, 50.0)
        """)
        
        return db_conn
    
    def test_table_exists(self, beneficiary_tables):
        """Test table existence check."""
        config = get_config()
        comparator = DataComparator(beneficiary_tables, config)
        
        assert comparator._table_exists('beneficiary_legacy_test') is True
        assert comparator._table_exists('nonexistent_table') is False
    
    def test_get_row_count(self, beneficiary_tables):
        """Test row count retrieval."""
        config = get_config()
        comparator = DataComparator(beneficiary_tables, config)
        
        count = comparator._get_row_count('beneficiary_legacy_test')
        assert count == 3
    
    def test_analyze_key_coverage(self, beneficiary_tables):
        """Test key coverage analysis."""
        config = get_config()
        comparator = DataComparator(beneficiary_tables, config)
        
        only_legacy, only_newsys, in_both = comparator._analyze_key_coverage(
            'beneficiary_legacy_test',
            'beneficiary_newsys_test',
            'DESYNPUF_ID'
        )
        
        # ID003 only in legacy, ID004 only in newsys, ID001+ID002 in both
        assert only_legacy == 1
        assert only_newsys == 1
        assert in_both == 2
    
    def test_count_duplicate_keys(self, beneficiary_tables):
        """Test duplicate key counting."""
        config = get_config()
        comparator = DataComparator(beneficiary_tables, config)
        
        # No duplicates in sample data
        dups = comparator._count_duplicate_keys('beneficiary_legacy_test', 'DESYNPUF_ID')
        assert dups == 0
    
    def test_compare_fields(self, beneficiary_tables):
        """Test field-level comparison."""
        config = get_config()
        comparator = DataComparator(beneficiary_tables, config)
        
        counts, rates = comparator._compare_fields(
            'beneficiary_legacy_test',
            'beneficiary_newsys_test',
            'DESYNPUF_ID'
        )
        
        # MEDREIMB_IP should have 1 mismatch (ID002: 2000 vs 2100)
        assert counts.get('MEDREIMB_IP', 0) == 1
        # 1 mismatch out of 2 matched records = 50%
        assert rates.get('MEDREIMB_IP', 0) == 50.0
    
    def test_comparison_result_dataclass(self):
        """Test ComparisonResult dataclass initialization."""
        result = ComparisonResult(
            table_pair='test_comparison',
            legacy_table='legacy_test',
            newsys_table='newsys_test'
        )
        
        assert result.legacy_row_count == 0
        assert result.newsys_row_count == 0
        assert result.field_mismatch_counts == {}
        assert result.errors == []


class TestIntegration:
    """Integration tests using temporary files."""
    
    def test_csv_ingestion(self, tmp_path):
        """Test CSV file ingestion."""
        # Create temporary CSV file
        csv_path = tmp_path / "test_data.csv"
        with open(csv_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['id', 'name', 'value'])
            writer.writeheader()
            writer.writerows([
                {'id': '1', 'name': 'Test1', 'value': '100'},
                {'id': '2', 'name': 'Test2', 'value': '200'},
            ])
        
        # Load into DuckDB
        conn = duckdb.connect()
        conn.execute(f"""
            CREATE TABLE test_table AS
            SELECT * FROM read_csv_auto('{csv_path}')
        """)
        
        # Verify
        result = conn.execute("SELECT COUNT(*) FROM test_table").fetchone()
        assert result[0] == 2
        
        conn.close()
    
    def test_full_comparison_workflow(self, tmp_path):
        """Test complete comparison workflow with temp files."""
        # Create legacy CSV
        legacy_csv = tmp_path / "legacy.csv"
        with open(legacy_csv, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['KEY_ID', 'AMOUNT'])
            writer.writeheader()
            writer.writerows([
                {'KEY_ID': 'A001', 'AMOUNT': '100.00'},
                {'KEY_ID': 'A002', 'AMOUNT': '200.00'},
                {'KEY_ID': 'A003', 'AMOUNT': '300.00'},
            ])
        
        # Create newsys CSV (with differences)
        newsys_csv = tmp_path / "newsys.csv"
        with open(newsys_csv, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['KEY_ID', 'AMOUNT'])
            writer.writeheader()
            writer.writerows([
                {'KEY_ID': 'A001', 'AMOUNT': '100.00'},  # Match
                {'KEY_ID': 'A002', 'AMOUNT': '250.00'},  # Diff
                {'KEY_ID': 'A004', 'AMOUNT': '400.00'},  # New
            ])
        
        # Load into DuckDB
        conn = duckdb.connect()
        conn.execute(f"CREATE TABLE legacy AS SELECT * FROM read_csv_auto('{legacy_csv}')")
        conn.execute(f"CREATE TABLE newsys AS SELECT * FROM read_csv_auto('{newsys_csv}')")
        
        # Run comparison
        config = get_config()
        comparator = DataComparator(conn, config)
        
        only_legacy, only_newsys, in_both = comparator._analyze_key_coverage(
            'legacy', 'newsys', 'KEY_ID'
        )
        
        assert only_legacy == 1  # A003
        assert only_newsys == 1  # A004
        assert in_both == 2      # A001, A002
        
        conn.close()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
