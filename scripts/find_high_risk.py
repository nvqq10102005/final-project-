import pandas as pd
from sklearn.ensemble import RandomForestClassifier

df = pd.read_csv('data/ZeroTrust_Encoded_Data.csv')
X = df[['Timestamp','Is_Known_Device','Device_Type','Location']]
y = df['Target_Class']
model = RandomForestClassifier(n_estimators=100, max_depth=10, min_samples_split=5, random_state=42)
model.fit(X, y)
probs = model.predict_proba(X)[:,1]
idx = (probs>0.5).nonzero()[0]
print('found', len(idx), 'high-risk rows')
for i in idx[:10]:
    print(df.iloc[i].to_dict(), 'risk', probs[i])
