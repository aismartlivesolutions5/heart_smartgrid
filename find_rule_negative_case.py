import numpy as np

from stemi_rule_engine import analyze_st_elevation_tensor

x_path = r"C:\Users\bevar\hack\ptbxl_multilabel_prepared_exact_locked\X.npy"

X = np.load(x_path)

print("Dataset shape:", X.shape)

negative_cases = []

for idx in range(len(X)):
    result = analyze_st_elevation_tensor(
        X[idx],
        sampling_rate_hz=100,
        age=58,
        gender="Male",
        unit="normalized",
        source={"mode": "scan", "index": idx},
    )

    if result.get("rule_positive") is False:
        negative_cases.append({
            "index": idx,
            "risk_level": result.get("risk_level"),
            "clinical_flag": result.get("clinical_flag"),
            "r_peak_count": result.get("r_peak_count"),
            "heart_rate": result.get("heart_rate_bpm_estimate"),
            "max_st": result.get("max_st_elevation_mm"),
            "reason": result.get("reason"),
            "warnings": result.get("warnings"),
        })

        print("\nFOUND NEGATIVE CASE")
        print("Index:", idx)
        print("Risk:", result.get("risk_level"))
        print("Clinical flag:", result.get("clinical_flag"))
        print("R peaks:", result.get("r_peak_count"))
        print("Heart rate:", result.get("heart_rate_bpm_estimate"))
        print("Max ST:", result.get("max_st_elevation_mm"))
        print("Reason:", result.get("reason"))
        print("Warnings:", result.get("warnings"))

        if len(negative_cases) >= 5:
            break

print("\nTotal negative examples found:", len(negative_cases))
print("Negative indices:", [x["index"] for x in negative_cases])


$body = @{
    case_id = "rule_primary_false_case_001"
    x_path = "C:\Users\bevar\hack\ptbxl_multilabel_prepared_exact_locked\X.npy"
    index = 6
    sampling_rate_hz = 100
    age = 58
    gender = "Male"
    unit = "normalized"

    include_cnn_support = $false

    symptom_onset_time = "2026-04-15T09:05:00"
    ecg_time = "2026-04-15T09:28:00"
    incident_time = "2026-04-15T09:00:00"

    pulse_bpm = 82
    systolic_bp = 122
    diastolic_bp = 78
    spo2 = 98

    chest_pain = "No"
    chest_pain_type = "no active chest pain"
    dyspnea_class = "No"
    syncope = "No"
    finding_in_ecg = "ST elevation rule engine negative case"
    other_findings = "False case workflow test"

    primary_pci_available_within_target = $true
    absolute_contraindications = @()
    relative_contraindications = @()
    missing_critical_data = @()
} | ConvertTo-Json -Depth 6

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8070/evaluate-stemi-rule-from-x" `
  -Method POST `
  -ContentType "application/json" `
  -Body $body