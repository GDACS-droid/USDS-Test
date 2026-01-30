"""
Configuration module for claims comparison tool.

Defines file patterns, column mappings, and comparison settings.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class FilePatterns:
    """File naming patterns for discovery."""
    # Beneficiary summary files
    beneficiary_pattern: str = "DE1_0_{year}_Beneficiary_Summary_File_Sample_1.csv"
    beneficiary_newsys_pattern: str = "DE1_0_{year}_Beneficiary_Summary_File_Sample_1_NEWSYSTEM.csv"
    
    # Carrier claims files
    carrier_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}.csv"
    carrier_newsys_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}_NEWSYSTEM.csv"
    
    # Profiling files
    carrier_summary_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}_summary.json"
    carrier_newsys_summary_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}_NEWSYSTEM_summary.json"
    carrier_keys_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}_keys.csv"
    carrier_newsys_keys_pattern: str = "DE1_0_2008_to_2010_Carrier_Claims_Sample_{sample}_NEWSYSTEM_keys.csv"


@dataclass
class ColumnConfig:
    """Column configuration for each file type."""
    
    # Beneficiary summary key columns
    beneficiary_key: List[str] = field(default_factory=lambda: ["DESYNPUF_ID"])
    
    # Carrier claims key columns  
    carrier_key: List[str] = field(default_factory=lambda: ["CLM_ID"])
    carrier_composite_key: List[str] = field(default_factory=lambda: ["DESYNPUF_ID", "CLM_ID"])
    
    # Beneficiary columns for comparison
    beneficiary_numeric_cols: List[str] = field(default_factory=lambda: [
        "MEDREIMB_IP", "BENRES_IP", "PPPYMT_IP",
        "MEDREIMB_OP", "BENRES_OP", "PPPYMT_OP",
        "MEDREIMB_CAR", "BENRES_CAR", "PPPYMT_CAR"
    ])
    
    beneficiary_categorical_cols: List[str] = field(default_factory=lambda: [
        "BENE_SEX_IDENT_CD", "BENE_RACE_CD", "BENE_ESRD_IND",
        "SP_STATE_CODE", "BENE_COUNTY_CD",
        "BENE_HI_CVRAGE_TOT_MONS", "BENE_SMI_CVRAGE_TOT_MONS",
        "BENE_HMO_CVRAGE_TOT_MONS", "PLAN_CVRG_MOS_NUM",
        "SP_ALZHDMTA", "SP_CHF", "SP_CHRNKIDN", "SP_CNCR",
        "SP_COPD", "SP_DEPRESSN", "SP_DIABETES", "SP_ISCHMCHT",
        "SP_OSTEOPRS", "SP_RA_OA", "SP_STRKETIA"
    ])
    
    beneficiary_date_cols: List[str] = field(default_factory=lambda: [
        "BENE_BIRTH_DT", "BENE_DEATH_DT"
    ])
    
    # Carrier claims payment columns (line-level amounts)
    carrier_payment_cols: List[str] = field(default_factory=lambda: [
        "LINE_NCH_PMT_AMT", "LINE_BENE_PTB_DDCTBL_AMT",
        "LINE_BENE_PRMRY_PYR_PD_AMT", "LINE_COINSRNC_AMT",
        "LINE_ALOWD_CHRG_AMT"
    ])
    
    # Carrier claims date columns
    carrier_date_cols: List[str] = field(default_factory=lambda: [
        "CLM_FROM_DT", "CLM_THRU_DT"
    ])
    
    # Carrier claims code columns
    carrier_code_cols: List[str] = field(default_factory=lambda: [
        "ICD9_DGNS_CD", "HCPCS_CD", "LINE_ICD9_DGNS_CD", "LINE_PRCSG_IND_CD"
    ])
    
    # Carrier claims provider columns
    carrier_provider_cols: List[str] = field(default_factory=lambda: [
        "PRF_PHYSN_NPI", "TAX_NUM"
    ])


@dataclass  
class ComparisonConfig:
    """Configuration for comparison behavior."""
    
    # Tolerance for numeric comparisons (for floating point)
    numeric_tolerance: float = 0.01
    
    # Sample size for debugging (None = use all data)
    sample_size: Optional[int] = None
    
    # Number of top differences to report
    top_n_diffs: int = 100
    
    # Years to process for beneficiary data
    years: List[str] = field(default_factory=lambda: ["2008", "2009", "2010"])
    
    # Samples to process for carrier data
    samples: List[str] = field(default_factory=lambda: ["1A", "1B"])
    
    # Chunk size for reading large files
    chunk_size: int = 100000
    
    # Maximum memory threshold (in MB) before using streaming
    max_memory_mb: int = 500


@dataclass
class Config:
    """Main configuration container."""
    
    file_patterns: FilePatterns = field(default_factory=FilePatterns)
    columns: ColumnConfig = field(default_factory=ColumnConfig)
    comparison: ComparisonConfig = field(default_factory=ComparisonConfig)
    
    # Directory paths (to be set by CLI)
    legacy_dir: Optional[Path] = None
    newsys_dir: Optional[Path] = None
    output_dir: Optional[Path] = None
    db_path: Optional[Path] = None
    
    def validate(self) -> bool:
        """Validate configuration settings."""
        errors = []
        
        if self.legacy_dir and not self.legacy_dir.exists():
            errors.append(f"Legacy directory does not exist: {self.legacy_dir}")
        
        if self.newsys_dir and not self.newsys_dir.exists():
            errors.append(f"New system directory does not exist: {self.newsys_dir}")
            
        if errors:
            for error in errors:
                logger.error(error)
            return False
        return True
    
    def get_beneficiary_files(self, year: str) -> tuple:
        """Get beneficiary file paths for a given year."""
        legacy_file = self.legacy_dir / self.file_patterns.beneficiary_pattern.format(year=year)
        newsys_file = self.newsys_dir / self.file_patterns.beneficiary_newsys_pattern.format(year=year)
        return legacy_file, newsys_file
    
    def get_carrier_files(self, sample: str) -> tuple:
        """Get carrier claims file paths for a given sample."""
        legacy_file = self.legacy_dir / self.file_patterns.carrier_pattern.format(sample=sample)
        newsys_file = self.newsys_dir / self.file_patterns.carrier_newsys_pattern.format(sample=sample)
        return legacy_file, newsys_file
    
    def get_profiling_files(self, sample: str) -> dict:
        """Get profiling artifact paths for a given sample."""
        base_dir = self.legacy_dir  # Assuming profiling files are with legacy data
        return {
            'legacy_summary': base_dir / self.file_patterns.carrier_summary_pattern.format(sample=sample),
            'newsys_summary': base_dir / self.file_patterns.carrier_newsys_summary_pattern.format(sample=sample),
            'legacy_keys': base_dir / self.file_patterns.carrier_keys_pattern.format(sample=sample),
            'newsys_keys': base_dir / self.file_patterns.carrier_newsys_keys_pattern.format(sample=sample),
        }


def get_config() -> Config:
    """Get default configuration instance."""
    return Config()
