
import zipfile
import pandas as pd
from io import BytesIO

zip_path = "data/bundesliga_2023_24/details.zip"

with zipfile.ZipFile(zip_path, "r") as archive:
    csv_files = [
        name for name in archive.namelist()
        if name.endswith(".csv")
    ]

    for filename in csv_files:
        with archive.open(filename) as file:
            df = pd.read_csv(BytesIO(file.read()))

        print("\n" + "=" * 55)
        print("FILE:", filename)
        print("ROWS:", len(df))
        print("COLUMNS:", list(df.columns))
        print("\nSAMPLE:")
        print(df.head(2).to_string(index=False))

print("\nTACTIX | DETAILS INSPECTION COMPLETE")
