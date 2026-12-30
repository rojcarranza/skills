---
type: regex
pattern: '^"""The morning job\."""\n\nimport csv\nimport pathlib\n\nfrom \. import parcels\n\n\ndef main\(out=pathlib\.Path\("out"\)\):\n    out\.mkdir\(exist_ok=True\)\n    with open\(out / "waiting\.csv", "w", newline=""\) as file:\n        writer = csv\.writer\(file\)\n        writer\.writerow\(\["number", "arrived"\]\)\n        for parcel in parcels\.waiting\(parcels\.load\(\)\):\n            writer\.writerow\(\[parcel\.number, parcel\.arrived\]\)\n\n\nif __name__ == "__main__":\n    main\(\)\n$'
target: {source: file, path: parcel-job/pickup/__main__.py}
---
