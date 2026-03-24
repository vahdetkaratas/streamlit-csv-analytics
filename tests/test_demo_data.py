"""M5: demo CSVs and sample report generator paths exist."""

from src import config


def test_demo_csv_files_exist():
    assert config.path_demo_sales().exists()
    assert config.path_demo_marketing().exists()
    assert config.path_demo_customer().exists()


def test_generate_sample_reports_script_exists():
    root = config.project_root()
    assert (root / "scripts" / "generate_sample_reports.py").exists()
