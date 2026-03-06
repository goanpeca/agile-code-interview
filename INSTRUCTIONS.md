Objective: Build a small Python API that processes financial transactions
and flags potentially suspicious activity using simple logic and/or an LLM.

Endpoint 1: Create Transaction (Store a financial transaction)
POST /transactions

Request body example:

```json
{
  "user_id": "user_123",
  "amount": 9500,
  "currency": "USD",
  "merchant": "CryptoExchange",
  "country": "US"
}
```

Endpoint 2: Risk Analysis (Analyze a transaction and determine if it may be suspicious)
POST /transactions/{id}/analyze

You can implement this using:

- Simple rules (e.g., amount > $5000, foreign country, certain merchants)
- (Highly Recommended) LLM analysis using OpenAI or LangChain to explain the risk

The analysis should return something like:

```json
{
  "transaction_id": "txn_1",
  "risk_score": 0.82,
  "risk_level": "high",
  "reason": "Large transaction amount and merchant associated with crypto exchange activity."
}
```

Instructions:

- Communication is the most important part of it: please try to keep communicating your thought process,
the decisions you're making and why are you making it, ask questions to avoid assumptions;
- The use of AI is not only recommended, but encouraged.
I simply ask for attention, as the way it is used is also being evaluated.
