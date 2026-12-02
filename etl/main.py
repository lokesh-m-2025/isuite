"""Main ETL pipeline entry point."""

import argparse
import sys
from datetime import datetime
from typing import Any

from etl.config import PipelineConfig
from etl.loader import SnowflakeLoader
from etl.logger import StructuredLogger
from etl.s3_handler import S3Handler
from etl.transformer import DataTransformer


class ETLPipeline:
    """Main ETL orchestration."""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.logger = StructuredLogger(
            "etl_pipeline", config.log_dir, config.log_level
        )
        self.s3_handler = S3Handler(
            config.s3.region,
            self.logger,
            max_retries=config.max_retries,
            retry_backoff_seconds=config.retry_backoff_seconds,
        )
        self.loader = SnowflakeLoader(
            config.snowflake,
            self.logger,
            max_retries=config.max_retries,
            retry_backoff_seconds=config.retry_backoff_seconds,
        )

    def run(self) -> int:
        """Execute the ETL pipeline.

        Returns 0 on success, 1 on failure.
        """
        processing_date_str = self.config.processing_date.strftime("%Y-%m-%d")
        self.logger.info(
            f"Starting ETL pipeline for {processing_date_str}",
            processing_date=processing_date_str,
        )

        try:
            # Read CSV from S3
            s3_path = self.config.get_input_s3_path()
            self.logger.info(f"Reading from {s3_path}")
            df = self.s3_handler.read_csv(s3_path)

            if df.empty:
                self.logger.warning("No data found in source file")
                self._record_execution("warning", {
                    "total_records": 0,
                    "loaded_records": 0,
                    "rejected_records": 0,
                })
                return 0

            # Transform
            transformer = DataTransformer(self.logger)
            df_transformed = transformer.transform(df)

            # Export rejected records
            if transformer.rejected_records:
                quarantine_path = self.config.get_quarantine_s3_path(
                    f"rejected_records_{processing_date_str}.json"
                )
                self.s3_handler.write_json(
                    quarantine_path, {"rejected_records": transformer.rejected_records}
                )
                self.logger.info(
                    f"Exported {len(transformer.rejected_records)} rejected records"
                )

            # Connect to Snowflake and load
            self.loader.connect()
            try:
                self.loader.create_table_if_not_exists()
                rows_loaded = self.loader.load_full(
                    df_transformed, processing_date_str
                )

                # Record metadata
                self.loader.record_processing_metadata(
                    processing_date_str,
                    "success",
                    {
                        "total_records": len(df),
                        "loaded_records": rows_loaded,
                        "rejected_records": len(transformer.rejected_records),
                    },
                )

                # Export execution log
                log_path = self.config.get_execution_log_s3_path()
                self.s3_handler.write_json(log_path, self.logger.get_execution_summary())

                self.logger.info(
                    f"Pipeline completed successfully. "
                    f"Loaded {rows_loaded} / {len(df)} records."
                )
                self.logger.record_metric("status", "success")
                return 0

            finally:
                self.loader.close()

        except Exception as e:
            self.logger.error(f"Pipeline failed: {e}", error=str(e))
            self.logger.record_metric("status", "failed")
            self._record_execution("failed", {"error_message": str(e)})
            return 1

    def _record_execution(
        self, status: str, details: dict[str, Any]
    ) -> None:
        """Record execution summary to S3."""
        try:
            execution_summary = self.logger.get_execution_summary()
            execution_summary["status"] = status
            execution_summary.update(details)
            log_path = self.config.get_execution_log_s3_path()
            self.s3_handler.write_json(log_path, execution_summary)
        except Exception as e:
            self.logger.warning(
                f"Failed to record execution summary: {e}",
                error=str(e),
            )


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="CSV to Snowflake ETL Pipeline")
    parser.add_argument(
        "--processing-date",
        type=str,
        help="Processing date in YYYY-MM-DD format (defaults to yesterday)",
    )
    args = parser.parse_args()

    processing_date = None
    if args.processing_date:
        try:
            processing_date = datetime.strptime(args.processing_date, "%Y-%m-%d")
        except ValueError:
            print(
                "Invalid date format. Use YYYY-MM-DD.",
                file=sys.stderr,
            )
            return 1

    try:
        config = PipelineConfig.from_env(processing_date)
    except Exception as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 1

    pipeline = ETLPipeline(config)
    return pipeline.run()


if __name__ == "__main__":
    sys.exit(main())
