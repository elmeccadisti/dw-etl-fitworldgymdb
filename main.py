
"""
MAIN ETL PIPELINE
FIT-WORLD GYM DATA WAREHOUSE

Pipeline:
    1. Extract
    2. Transform
    3. Load
    4. Validate
"""

import time
from datetime import datetime

from etl.extract import extract_data
from etl.transform import transform_data
from etl.load import load_data
from etl.validate import validate_data


# =====================================================
# MAIN PIPELINE
# =====================================================

def run_pipeline():

    start_time = datetime.now()
    start_clock = time.perf_counter()

    print("\n" + "=" * 60)
    print("FIT-WORLD GYM ETL PIPELINE")
    print("=" * 60)

    print(f"Start time: {start_time}")

    try:

        # STEP 1: EXTRACT
        print("\n" + "=" * 60)
        print("STEP 1: EXTRACTION")
        print("=" * 60)

        extract_data()

        # STEP 2: TRANSFORM
        print("\n" + "=" * 60)
        print("STEP 2: TRANSFORMATION")
        print("=" * 60)

        transform_data()

        # STEP 3: LOAD
        print("\n" + "=" * 60)
        print("STEP 3: LOADING")
        print("=" * 60)

        load_data()

        # STEP 4: VALIDATE
        print("\n" + "=" * 60)
        print("STEP 4: VALIDATION")
        print("=" * 60)

        validation_result = validate_data()

        if not validation_result:
            raise RuntimeError(
                "Data validation failed. "
                "Please check the validation results."
            )

        # PIPELINE SUCCESS
        end_time = datetime.now()
        duration = time.perf_counter() - start_clock

        print("\n" + "=" * 60)
        print("ETL PIPELINE SUCCESS")
        print("=" * 60)

        print(f"Start time : {start_time}")
        print(f"End time   : {end_time}")
        print(f"Duration   : {duration:.3f} seconds")
        print("Status     : SUCCESS")

        print("\nAll ETL steps completed successfully.")

    except Exception as error:

        end_time = datetime.now()
        duration = time.perf_counter() - start_clock

        print("\n" + "=" * 60)
        print("ETL PIPELINE FAILED")
        print("=" * 60)

        print(f"Start time : {start_time}")
        print(f"End time   : {end_time}")
        print(f"Duration   : {duration:.3f} seconds")
        print("Status     : FAILED")
        print(f"Error      : {error}")

        raise


# =====================================================
# RUN PIPELINE
# =====================================================

if __name__ == "__main__":
    run_pipeline()
