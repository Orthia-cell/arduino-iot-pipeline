import json

data = [
    13.397882070886084,
    13.644014308047494,
    14.497191057231765,
    14.513942329577228,
    14.515844732938039,
    14.521130705278232,
    14.520737533781855,
    14.518104065729919,
    14.522747076985564,
    14.522921819872844,
    14.52274830067525,
    14.526602769031205,
    14.527115649167541,
    14.338908273554358,
    14.03153452793313,
    13.824719492949587,
    13.682064433615851,
    13.5961757105822,
    13.517850809442631,
    13.4617744744157,
    13.427334278074811,
    13.393172447395855,
    13.366405923939285,
    13.335682507677,
    13.326864608819934
]

current = 13.330615043640137

min_v = min(data)
max_v = max(data)
avg_v = sum(data) / len(data)
swing = max_v - min_v

print(f"Current: {current:.3f} V")
print(f"Min: {min_v:.3f} V")
print(f"Max: {max_v:.3f} V")
print(f"Avg: {avg_v:.3f} V")
print(f"Swing: {swing:.3f} V")

# Check alerts
low_alert = current < 13.0
high_alert = current > 15.2
print(f"Low alert: {low_alert}")
print(f"High alert: {high_alert}")

# Determine status
if current < 12.0:
    status = "CRITICAL LOW"
elif current < 13.0:
    status = "LOW - Attention Needed"
elif current < 12.8:
    status = "Below Nominal"
elif current < 14.4:
    status = "Nominal / Normal"
elif current < 14.6:
    status = "Charged"
else:
    status = "Full"
print(f"Status: {status}")
