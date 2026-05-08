
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


CANONICAL_12_LEADS = [
    "I", "II", "III", "aVR", "aVL", "aVF",
    "V1", "V2", "V3", "V4", "V5", "V6",
]

LEAD_ALIASES = {
    "1": "I",
    "lead1": "I",
    "i": "I",
    "2": "II",
    "lead2": "II",
    "ii": "II",
    "3": "III",
    "lead3": "III",
    "iii": "III",
    "avr": "aVR",
    "avl": "aVL",
    "avf": "aVF",
    "v1": "V1",
    "v2": "V2",
    "v3": "V3",
    "v4": "V4",
    "v5": "V5",
    "v6": "V6",
}


@dataclass
class LeadSignal:
    lead: str
    samples: list[float]
    sample_rate_hz: float | None = None
    units: str | None = None

    @property
    def sample_count(self) -> int:
        return len(self.samples)

    @property
    def duration_seconds(self) -> float | None:
        if self.sample_rate_hz and self.sample_rate_hz > 0:
            return self.sample_count / self.sample_rate_hz
        return None


@dataclass
class ECGRecord:
    source_path: str
    format: str
    leads: dict[str, LeadSignal]
    patient_id: str | None = None
    acquisition_datetime: str | None = None
    sample_rate_hz: float | None = None
    units: str | None = None
    metadata: dict[str, Any] | None = None

    def to_summary(self) -> dict[str, Any]:
        lead_summary = {}
        for lead_name in sorted(self.leads.keys(), key=_lead_sort_key):
            sig = self.leads[lead_name]
            lead_summary[lead_name] = {
                "sample_count": sig.sample_count,
                "sample_rate_hz": sig.sample_rate_hz,
                "duration_seconds": sig.duration_seconds,
                "units": sig.units,
                "min": min(sig.samples) if sig.samples else None,
                "max": max(sig.samples) if sig.samples else None,
                "mean": statistics.fmean(sig.samples) if sig.samples else None,
            }
        return {
            "source_path": self.source_path,
            "format": self.format,
            "patient_id": self.patient_id,
            "acquisition_datetime": self.acquisition_datetime,
            "sample_rate_hz": self.sample_rate_hz,
            "units": self.units,
            "available_leads": sorted(self.leads.keys(), key=_lead_sort_key),
            "lead_count": len(self.leads),
            "lead_summary": lead_summary,
            "metadata": self.metadata or {},
        }


def _lead_sort_key(lead: str) -> tuple[int, str]:
    if lead in CANONICAL_12_LEADS:
        return (0, str(CANONICAL_12_LEADS.index(lead)).zfill(2))
    return (1, lead)


def _normalize_lead_name(raw: str) -> str:
    text = re.sub(r"[^a-zA-Z0-9]", "", str(raw or "").strip()).lower()
    if not text:
        return str(raw).strip()
    return LEAD_ALIASES.get(text, str(raw).strip())


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _numbers_from_text(text: str) -> list[float]:
    if not text:
        return []
    parts = re.split(r"[\s,;|]+", text.strip())
    out: list[float] = []
    for part in parts:
        if not part:
            continue
        num = _safe_float(part)
        if num is not None:
            out.append(num)
    return out


def _resample_linear(samples: list[float], source_hz: float, target_hz: float) -> list[float]:
    if not samples:
        return []
    if source_hz <= 0 or target_hz <= 0 or math.isclose(source_hz, target_hz):
        return list(samples)

    duration = (len(samples) - 1) / source_hz if len(samples) > 1 else 0.0
    new_len = int(round(duration * target_hz)) + 1 if duration > 0 else len(samples)
    if new_len <= 1:
        return [samples[0]]

    out: list[float] = []
    for i in range(new_len):
        t = i / target_hz
        src_pos = t * source_hz
        left = int(math.floor(src_pos))
        right = min(left + 1, len(samples) - 1)
        frac = src_pos - left
        if left >= len(samples) - 1:
            out.append(samples[-1])
        else:
            val = samples[left] * (1 - frac) + samples[right] * frac
            out.append(float(val))
    return out


def _strip_namespace(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


class ECGXMLCSVParser:
    def parse(
        self,
        input_path: str | Path,
        *,
        target_sample_rate_hz: float | None = None,
        expected_leads: Iterable[str] | None = None,
    ) -> ECGRecord:
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")

        expected = list(expected_leads or CANONICAL_12_LEADS)

        if path.suffix.lower() == ".csv":
            record = self._parse_csv(path)
        elif path.suffix.lower() == ".xml":
            record = self._parse_xml(path)
        else:
            raise ValueError(f"Unsupported file type: {path.suffix}. Use .csv or .xml")

        return self._normalize_record(record, expected_leads=expected, target_sample_rate_hz=target_sample_rate_hz)

    def _normalize_record(
        self,
        record: ECGRecord,
        *,
        expected_leads: list[str],
        target_sample_rate_hz: float | None,
    ) -> ECGRecord:
        normalized_leads: dict[str, LeadSignal] = {}
        for raw_name, signal in record.leads.items():
            canonical = _normalize_lead_name(raw_name)
            if not canonical or not signal.samples:
                continue
            normalized_leads[canonical] = LeadSignal(
                lead=canonical,
                samples=list(signal.samples),
                sample_rate_hz=signal.sample_rate_hz or record.sample_rate_hz,
                units=signal.units or record.units,
            )

        if target_sample_rate_hz:
            for lead_name, signal in list(normalized_leads.items()):
                src_hz = signal.sample_rate_hz or record.sample_rate_hz
                if src_hz:
                    normalized_leads[lead_name] = LeadSignal(
                        lead=lead_name,
                        samples=_resample_linear(signal.samples, float(src_hz), float(target_sample_rate_hz)),
                        sample_rate_hz=float(target_sample_rate_hz),
                        units=signal.units,
                    )

        ordered = {}
        for lead in expected_leads:
            if lead in normalized_leads:
                ordered[lead] = normalized_leads[lead]
        for lead in sorted(normalized_leads.keys(), key=_lead_sort_key):
            if lead not in ordered:
                ordered[lead] = normalized_leads[lead]

        return ECGRecord(
            source_path=record.source_path,
            format=record.format,
            leads=ordered,
            patient_id=record.patient_id,
            acquisition_datetime=record.acquisition_datetime,
            sample_rate_hz=target_sample_rate_hz or record.sample_rate_hz,
            units=record.units,
            metadata=record.metadata or {},
        )

    def _parse_csv(self, path: Path) -> ECGRecord:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            header_lookup = {h.lower(): h for h in headers}

            lead_cols = {}
            for h in headers:
                canonical = _normalize_lead_name(h)
                if canonical in CANONICAL_12_LEADS:
                    lead_cols[h] = canonical

            if lead_cols:
                leads_data = {lead: [] for lead in lead_cols.values()}
                patient_id = None
                acquisition_datetime = None
                sample_rate_hz = None

                for row in reader:
                    if patient_id is None and "patient_id" in header_lookup:
                        patient_id = row.get(header_lookup["patient_id"]) or patient_id
                    if acquisition_datetime is None and "acquisition_datetime" in header_lookup:
                        acquisition_datetime = row.get(header_lookup["acquisition_datetime"]) or acquisition_datetime

                    if sample_rate_hz is None:
                        if "sample_rate_hz" in header_lookup:
                            sample_rate_hz = _safe_float(row.get(header_lookup["sample_rate_hz"]))
                        elif "fs" in header_lookup:
                            sample_rate_hz = _safe_float(row.get(header_lookup["fs"]))

                    for raw_col, canonical_lead in lead_cols.items():
                        val = _safe_float(row.get(raw_col))
                        if val is not None:
                            leads_data[canonical_lead].append(val)

                leads = {
                    lead: LeadSignal(lead=lead, samples=samples, sample_rate_hz=sample_rate_hz, units="mV")
                    for lead, samples in leads_data.items() if samples
                }
                if leads:
                    return ECGRecord(
                        source_path=str(path),
                        format="csv",
                        leads=leads,
                        patient_id=patient_id,
                        acquisition_datetime=acquisition_datetime,
                        sample_rate_hz=sample_rate_hz,
                        units="mV",
                        metadata={"csv_mode": "wide_rows"},
                    )

        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers = [h.lower() for h in (reader.fieldnames or [])]
            if not {"lead_name", "samples"}.issubset(set(headers)):
                raise ValueError(
                    "Unsupported CSV layout. Expected either wide lead columns or columnar rows with lead_name and samples."
                )

            leads: dict[str, LeadSignal] = {}
            patient_id = None
            acquisition_datetime = None
            sample_rate_hz = None
            units = "mV"

            for row in reader:
                key_map = {str(k).lower(): v for k, v in row.items()}
                lead = _normalize_lead_name(key_map.get("lead_name", ""))
                samples = _numbers_from_text(key_map.get("samples", ""))
                sr = _safe_float(key_map.get("sample_rate_hz")) or sample_rate_hz
                units = key_map.get("units") or units
                patient_id = key_map.get("patient_id") or patient_id
                acquisition_datetime = key_map.get("acquisition_datetime") or acquisition_datetime
                if sr is not None:
                    sample_rate_hz = sr

                if lead and samples:
                    leads[lead] = LeadSignal(lead=lead, samples=samples, sample_rate_hz=sr, units=units)

            if not leads:
                raise ValueError("CSV parsed, but no valid lead samples were found.")

            return ECGRecord(
                source_path=str(path),
                format="csv",
                leads=leads,
                patient_id=patient_id,
                acquisition_datetime=acquisition_datetime,
                sample_rate_hz=sample_rate_hz,
                units=units,
                metadata={"csv_mode": "columnar_rows"},
            )

    def _parse_xml(self, path: Path) -> ECGRecord:
        tree = ET.parse(path)
        root = tree.getroot()

        metadata: dict[str, Any] = {"xml_root_tag": _strip_namespace(root.tag)}
        patient_id = None
        acquisition_datetime = None
        sample_rate_hz = None
        units = "mV"
        leads: dict[str, LeadSignal] = {}

        for elem in root.iter():
            tag = _strip_namespace(elem.tag).lower()
            text = (elem.text or "").strip()

            if not patient_id and tag in {"patientid", "patient_id", "mrn", "id"} and text:
                patient_id = text
            if not acquisition_datetime and tag in {"acquisitiondatetime", "datetime", "studytime", "timestamp"} and text:
                acquisition_datetime = text
            if sample_rate_hz is None and tag in {"samplerate", "samplingrate", "sample_rate_hz", "fs", "frequency"} and text:
                val = _safe_float(text)
                if val is not None:
                    sample_rate_hz = val
            if tag in {"units", "unit"} and text:
                units = text

        for elem in root.iter():
            tag = _strip_namespace(elem.tag).lower()
            if tag not in {"lead", "ecglead", "waveformlead", "channel"}:
                continue

            attrib = {k.lower(): v for k, v in elem.attrib.items()}
            raw_name = attrib.get("name") or attrib.get("lead") or attrib.get("id") or attrib.get("label") or ""
            lead_name = _normalize_lead_name(raw_name)
            if not lead_name:
                continue

            lead_sr = _safe_float(attrib.get("sample_rate_hz")) or _safe_float(attrib.get("samplerate")) or _safe_float(attrib.get("fs")) or sample_rate_hz
            lead_units = attrib.get("units") or units

            samples = []
            if (elem.text or "").strip():
                samples = _numbers_from_text(elem.text or "")
            else:
                for child in elem:
                    ctag = _strip_namespace(child.tag).lower()
                    if ctag in {"samples", "signal", "waveform", "data", "digits"}:
                        samples = _numbers_from_text(child.text or "")
                        break

            if samples:
                leads[lead_name] = LeadSignal(lead=lead_name, samples=samples, sample_rate_hz=lead_sr, units=lead_units)

        if not leads:
            for elem in root.iter():
                tag = _strip_namespace(elem.tag).lower()
                if tag not in {"leaddata", "leadinfo", "leadrecord"}:
                    continue

                lead_name = None
                lead_sr = sample_rate_hz
                lead_units = units
                samples: list[float] = []

                for child in elem:
                    ctag = _strip_namespace(child.tag).lower()
                    ctext = (child.text or "").strip()
                    if ctag in {"leadid", "leadname", "leadlabel"} and ctext:
                        lead_name = _normalize_lead_name(ctext)
                    elif ctag in {"samplerate", "sample_rate_hz", "fs"} and ctext:
                        val = _safe_float(ctext)
                        if val is not None:
                            lead_sr = val
                    elif ctag in {"units", "unit"} and ctext:
                        lead_units = ctext
                    elif ctag in {"waveformdata", "samples", "signal", "data", "digits"} and ctext:
                        samples = _numbers_from_text(ctext)

                if lead_name and samples:
                    leads[lead_name] = LeadSignal(lead=lead_name, samples=samples, sample_rate_hz=lead_sr, units=lead_units)

        if not leads:
            raise ValueError("XML parsed, but no lead waveform data was found.")

        return ECGRecord(
            source_path=str(path),
            format="xml",
            leads=leads,
            patient_id=patient_id,
            acquisition_datetime=acquisition_datetime,
            sample_rate_hz=sample_rate_hz,
            units=units,
            metadata=metadata,
        )


def write_csv_template(output_path: str | Path) -> Path:
    path = Path(output_path)
    headers = ["time_sec", "sample_rate_hz"] + CANONICAL_12_LEADS
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for idx in range(10):
            row = [round(idx / 500.0, 6), 500]
            for lead_i in range(len(CANONICAL_12_LEADS)):
                row.append(round(math.sin((idx + 1) / 3.0 + lead_i * 0.2), 5))
            writer.writerow(row)
    return path


def write_xml_template(output_path: str | Path) -> Path:
    path = Path(output_path)
    root = ET.Element("ECG")
    ET.SubElement(root, "PatientID").text = "demo_patient"
    ET.SubElement(root, "AcquisitionDateTime").text = "2026-04-13T10:00:00"
    ET.SubElement(root, "SampleRate").text = "500"
    ET.SubElement(root, "Units").text = "mV"
    leads = ET.SubElement(root, "Leads")
    for lead_i, lead_name in enumerate(CANONICAL_12_LEADS):
        lead = ET.SubElement(leads, "Lead", name=lead_name, sample_rate_hz="500", units="mV")
        samples = [round(math.sin((idx + 1) / 3.0 + lead_i * 0.2), 5) for idx in range(10)]
        lead.text = " ".join(str(x) for x in samples)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Parse ECG XML/CSV into a normalized 12-lead structure.")
    parser.add_argument("--input", type=str, default="", help="Path to ECG XML or CSV file")
    parser.add_argument("--target-sample-rate", type=float, default=0.0, help="Optional resample rate in Hz")
    parser.add_argument("--summary-out", type=str, default="", help="Optional JSON file path to save summary")
    parser.add_argument("--print-template", choices=["csv", "xml"], default="", help="Write a starter ECG template")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    parser = ECGXMLCSVParser()

    if args.print_template:
        out = write_csv_template(Path.cwd() / "ecg_template.csv") if args.print_template == "csv" else write_xml_template(Path.cwd() / "ecg_template.xml")
        print(f"Template written: {out}")
        return 0

    if not args.input:
        print("Provide --input <file.xml|file.csv> or use --print-template csv|xml")
        return 1

    record = parser.parse(
        args.input,
        target_sample_rate_hz=args.target_sample_rate if args.target_sample_rate > 0 else None,
    )
    summary = record.to_summary()

    print("=" * 100)
    print("ECG PARSE COMPLETE")
    print(json.dumps(summary, indent=2))

    if args.summary_out:
        out_path = Path(args.summary_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("-" * 100)
        print(f"SUMMARY JSON SAVED: {out_path}")

    print("=" * 100)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
