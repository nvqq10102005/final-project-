import csv
import random
from datetime import datetime, timedelta

INPUT_CSV = "ZeroTrust_Auth_Dataset_10k.csv"
OUTPUT_CSV = "ZeroTrust_Auth_Dataset_50k.csv"  # original 10k + 40k extra

# read existing data to sample distributions
with open(INPUT_CSV, newline='', encoding='utf-8') as csvfile:
    reader = csv.DictReader(csvfile)
    rows = list(reader)

# extract unique categories for sampling
device_types = list({r['Device_Type'] for r in rows})
locations = list({r['Location'] for r in rows})
target_classes = list({r['Target_Class'] for r in rows})

# helper functions

def random_time():
    # return HH:MM 24h format
    hour = random.randint(0, 23)
    minute = random.randint(0, 59)
    return f"{hour:02d}:{minute:02d}"


def random_ip():
    return '.'.join(str(random.randint(0, 255)) for _ in range(4))


def random_bool():
    return random.choice(['True', 'False'])

# generate extra rows
extra_rows = []
for _ in range(40000):
    extra_rows.append({
        'Timestamp': random_time(),
        'IP_Address': random_ip(),
        'Device_Type': random.choice(device_types),
        'Location': random.choice(locations),
        'Is_Known_Device': random_bool(),
        'Target_Class': random.choice(target_classes),
    })

# write combined dataset
with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as csvfile:
    fieldnames = ['Timestamp', 'IP_Address', 'Device_Type', 'Location', 'Is_Known_Device', 'Target_Class']
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    writer.writeheader()
    # write original rows
    for r in rows:
        writer.writerow(r)
    # write extra
    for r in extra_rows:
        writer.writerow(r)

print(f"Combined dataset written to {OUTPUT_CSV} ({len(rows)+len(extra_rows)} rows)")
