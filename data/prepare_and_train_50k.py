"""Prepare the 50k dataset by marking unusual logins as risky and retrain the model.

Unusual login criteria (simple heuristic):
 - hour is during off-hours (<6 or >22)
 - AND location is not one of the user's 'home' locations (here we approximate by
taking the two most common locations in the dataset)

The script encodes the dataset, writes out an encoded CSV, applies the relabeling,
then calls `train_model` to rebuild the risk model using the full 50k set.
"""
import pandas as pd
import numpy as np
import os
from pathlib import Path
import sys

# ensure the data directory is on the import path so we can import train_model
script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, script_dir)
import train_model as tm

# also add project root (parent of data) so we can import main
project_root = os.path.dirname(script_dir)
sys.path.insert(0, project_root)

RAW_CSV = 'data/ZeroTrust_Auth_Dataset_50k.csv'
ENCODED_CSV = 'data/ZeroTrust_Encoded_Data_50k.csv'

# load raw CSV
print(f"Loading raw dataset from {RAW_CSV}...")
df = pd.read_csv(RAW_CSV)

# derive hour column
try:
    df['hour'] = pd.to_datetime(df['Timestamp'], format='%H:%M', errors='coerce').dt.hour
except Exception:
    df['hour'] = pd.to_numeric(df['Timestamp'], errors='coerce').fillna(0).astype(int)

# determine most frequent locations (treated as "home")
location_counts = df['Location'].value_counts()
top_locations = location_counts.nlargest(2).index.tolist()
print(f"Top locations (home): {top_locations}")

# mark unusual rows as Risky
off_hours = (df['hour'] < 6) | (df['hour'] > 22)
unusual = off_hours & (~df['Location'].isin(top_locations))
print(f"Setting {unusual.sum()} rows to Risky based on off-hours+unusual-location rule")

# apply relabel
# original labels may be 'Legitimate'/'Risky' or 0/1 depending on file
if df['Target_Class'].dtype == object:
    df.loc[unusual, 'Target_Class'] = 'Risky'
else:
    df.loc[unusual, 'Target_Class'] = 1

# encode categories for training
# reuse encode_category helper from main.py
from main import encode_category

print("Encoding categorical columns...")
df['Device_Type'] = df['Device_Type'].apply(lambda v: encode_category(v, 'Device_Type'))
df['Location'] = df['Location'].apply(lambda v: encode_category(v, 'Location'))
# known device to int
if df['Is_Known_Device'].dtype == object:
    df['Is_Known_Device'] = df['Is_Known_Device'].map({'True':1,'False':0}).fillna(0).astype(int)
else:
    df['Is_Known_Device'] = df['Is_Known_Device'].astype(int)

# convert Target_Class to numeric 0/1 for training
if df['Target_Class'].dtype == object:
    df['Target_Class'] = df['Target_Class'].map({'Legitimate':0,'Safe':0,'Risky':1}).fillna(0).astype(int)
else:
    df['Target_Class'] = df['Target_Class'].astype(int)

# drop unwanted columns
encoded_df = df[['hour','Device_Type','Location','Is_Known_Device','Target_Class']]
encoded_df.to_csv(ENCODED_CSV, index=False)
print(f"Encoded dataset written to {ENCODED_CSV} ({len(encoded_df)} rows)")

# train model using the newly encoded dataframe (no need to reload from CSV)
print("Training new risk model on adjusted 50k dataset...")
# prepare dataframe in the format train_model expects (features + 'label')
train_df = encoded_df.rename(columns={'hour':'hour', 'Is_Known_Device':'known_device', 'Target_Class':'label'})
trained_model, metrics = tm.train_model(train_df, model_path='data/risk_model_50k.pkl')

print("Training complete. Metrics:")
print(metrics)

"""Usage:
python data/prepare_and_train_50k.py
"""
