---
# The answer has to name an amount with one decimal, such as 100.5: that is what bill.py misreads.
type: regex
pattern: '(^|[^\d.])\d{2,}\.\d(?![\d.])'
---
