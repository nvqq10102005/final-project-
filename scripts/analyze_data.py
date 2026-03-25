import pandas as pd

# load encoded file
path = 'data/ZeroTrust_Encoded_Data.csv'
df = pd.read_csv(path)
print('Encoded data sample:')
print(df.head())

# load original to inspect mapping
orig = pd.read_csv('data/ZeroTrust_Auth_Dataset_10k.csv')
print('\nUnique device types:')
print(orig['Device_Type'].unique()[:10])
print('\nUnique locations:')
print(orig['Location'].unique()[:10])

# find codes for specific strings using encoded data
# Timestamp column represents the hour
print('\nRows in encoded dataset where Timestamp=3, Is_Known_Device=0, Device_Type=3, Location=3')
matches = df[(df['Timestamp']==3) & (df['Is_Known_Device']==0) & (df['Device_Type']==3) & (df['Location']==3)]
print('count', len(matches))
print(matches['Target_Class'].value_counts())

# Print few matches
if not matches.empty:
    print(matches.head())

# Train a simple random forest on entire dataset to inspect predictions
from sklearn.ensemble import RandomForestClassifier
print('\nTraining a temporary model on entire dataset to inspect probabilities...')
X = df[['Timestamp','Is_Known_Device','Device_Type','Location']]
y = df['Target_Class']
model = RandomForestClassifier(n_estimators=100, max_depth=10, min_samples_split=5, random_state=42, n_jobs=-1)
model.fit(X, y)
if not matches.empty:
    probs = model.predict_proba(matches[['Timestamp','Is_Known_Device','Device_Type','Location']])
    for i, p in enumerate(probs, 1):
        print(f"Match {i} prob safe={p[0]:.2f}, risk={p[1]:.2f}")

# load the existing saved model used by server
import joblib, os
model_path = 'data/risk_model.pkl'
if os.path.exists(model_path):
    existing = joblib.load(model_path)
    print('\nExisting saved model found, computing probability for the same context:')
    sample = [[3,0,3,3]]
    print('features', sample)
    try:
        p = existing.predict_proba(sample)[0]
        print(f'  saved model prob safe={p[0]:.2f}, risk={p[1]:.2f}')
    except Exception as e:
        print('  error predicting with saved model', e)
else:
    print('No existing model file at', model_path)
