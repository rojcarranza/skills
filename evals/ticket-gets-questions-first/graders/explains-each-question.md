---
# The whole answer: a start, then numbered questions, and each has the four parts before the next number.
type: regex
flags: is
pattern: '^(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?(?:(?:^|\n)[^\w\n]*\d\.\s(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?\bToday\b(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?Why it matters(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?Choices(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?I suggest(?:(?!(?:^|\n)[^\w\n]*\d\.\s).)*?)+$'
---
