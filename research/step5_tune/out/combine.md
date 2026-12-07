# B. 결합 (탐욕적, 학습 경로 200개)

| 단계 | 추가 항목 | 조합 | 학습 ΔCalmar | 학습 ΔIRR | 실제 Calmar | 채택 |
|---|---|---|---|---|---|---|
| 1 | defGold=100 | {'defGold': 100} | +0.009 | +0.64%p | 0.473 | ○ |
| 2 | stepIn=8 | {'defGold': 100, 'stepIn': 8} | +0.012 | +0.67%p | 0.497 | ○ |
| 3 | rebBand=5 | {'defGold': 100, 'stepIn': 8, 'rebBand': 5} | +0.013 | +0.65%p | 0.512 | ○ |
| 4 | matDays=420 | {'defGold': 100, 'stepIn': 8, 'rebBand': 5, 'matDays': 420} | +0.015 | +0.79%p | 0.522 | ○ |

최종 조합: {'defGold': 100, 'stepIn': 8, 'rebBand': 5, 'matDays': 420}
