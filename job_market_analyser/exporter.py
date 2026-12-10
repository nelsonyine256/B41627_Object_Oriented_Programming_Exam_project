"""Export analysis results to CSV, Excel and a Markdown summary."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from job_market_analyser.analysis.base import AnalysisResult
from job_market_analyser.utils import utc_now


class ReportExporter:
    """Writes results to files. Output folder is created on demand."""

    def __init__(self, output_dir: Path | str) -> None:
        self._output_dir = Path(output_dir)

    @staticmethod
    def _sheet_name(result: AnalysisResult, table: str) -> str:
        # Excel sheet names are limited to 31 characters.
        return f"{result.name[:12]}-{table}"[:31].replace("/", "-")

    def to_excel_bytes(self, results: list[AnalysisResult], jobs: pd.DataFrame | None = None) -> bytes:
        """Excel workbook (as bytes, so the dashboard can offer a download)."""
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            summary_rows = [{"analysis": r.name, "metric": k, "value": v}
                            for r in results for k, v in r.summary.items()]
            pd.DataFrame(summary_rows or [{"analysis": "-", "metric": "-", "value": "-"}]
                         ).to_excel(writer, sheet_name="Summary", index=False)
            for result in results:
                for table_name, table in result.tables.items():
                    table.to_excel(writer, sheet_name=self._sheet_name(result, table_name),
                                   index=table_name == "correlation_matrix")
            if jobs is not None:
                keep = [c for c in jobs.columns if c not in ("description",)]
                export = jobs[keep].copy()
                export["skills"] = export["skills"].apply(", ".join)
                export.to_excel(writer, sheet_name="Jobs", index=False)
        return buffer.getvalue()

    @staticmethod
    def jobs_to_csv_bytes(jobs: pd.DataFrame) -> bytes:
        export = jobs.drop(columns=["description"], errors="ignore").copy()
        export["skills"] = export["skills"].apply(", ".join)
        return export.to_csv(index=False).encode("utf-8")

    @staticmethod
    def to_markdown(results: list[AnalysisResult]) -> str:
        """Plain-text summary of every analysis."""
        lines = [f"# Job Market Analyser report", f"Generated {utc_now():%Y-%m-%d %H:%M} UTC", ""]
        for result in results:
            lines.append(f"## {result.name}")
            for key, value in result.summary.items():
                lines.append(f"- **{key}**: {value}")
            for note in result.notes:
                lines.append(f"- {note}")
            for table_name, table in result.tables.items():
                if table_name == "correlation_matrix":
                    continue
                lines += ["", f"### {table_name}", table.head(10).to_string(index=False)]
            lines.append("")
        return "\n".join(lines)

    def export_all(self, results: list[AnalysisResult], jobs: pd.DataFrame) -> dict[str, Path]:
        """Write the three files and return their paths."""
        self._output_dir.mkdir(parents=True, exist_ok=True)
        stamp = utc_now().strftime("%Y%m%d")
        paths = {
            "excel": self._output_dir / f"job_market_report_{stamp}.xlsx",
            "csv": self._output_dir / f"jobs_{stamp}.csv",
            "markdown": self._output_dir / f"summary_{stamp}.md",
        }
        paths["excel"].write_bytes(self.to_excel_bytes(results, jobs))
        paths["csv"].write_bytes(self.jobs_to_csv_bytes(jobs))
        paths["markdown"].write_text(self.to_markdown(results), encoding="utf-8")
        return paths
