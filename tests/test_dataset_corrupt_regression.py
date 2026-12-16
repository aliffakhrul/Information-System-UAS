from io import BytesIO

import pytest
from openpyxl import Workbook
from app.services.survey_lab import read_cohort
from app.services.individual_experiment_service import run


def test_invalid_excel_reports_friendly_value_error():
    with pytest.raises(ValueError, match="workbook Excel"):
        read_cohort(b"not an xlsx container")


def test_individual_run_surfaces_the_same_validation_error():
    with pytest.raises(ValueError, match="workbook Excel"):
        run("230605110123", b"not an xlsx container")


def test_missing_sheet_is_reported_separately():
    workbook = Workbook()
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    with pytest.raises(ValueError, match="Lembar"):
        read_cohort(buffer.getvalue())
