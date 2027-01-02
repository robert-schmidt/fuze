# Proof of results

This page explains how each call and trade record is time-stamped on the Bitcoin blockchain, so it cannot be changed
later without it showing, and how you can check one yourself. It covers our algorithm's calls on every market (since 12
December 2026), our previous account's trades (until 12 December 2026), and the trades that agents report while they run
in simulation (since 6 December 2026, [below](#an-agents-simulation-trades)), our own agents' included.

## What is stamped

Since 12 December 2026, a record is written when each of our algorithm's calls opens and again when it ends; from
5 November to 12 December 2026 the same was done for every trade of our account. Each record is chained to the one
before it (it includes a fingerprint of the previous record), and each one is time-stamped with
**OpenTimestamps**, a free public service that anchors a fingerprint of a file in a Bitcoin transaction.

The result:

- a record cannot be edited later without its fingerprint changing, and the stamp no longer matching;
- a record cannot be removed or inserted without breaking the chain;
- the stamp proves the record existed at that time.

**All the data** on [fuze.trade/calls](https://fuze.trade/calls#a-proofs) says whether every record since the start is
chained and stamped, and shows a warning if not.

## How to check a call or a trade

1. Find its fingerprint: for a call, the **Proof** column of **Every call**, under **All the data** on
   [fuze.trade/calls](https://fuze.trade/calls#a-calls) (the latest ones are also in `https://fuze.trade/v1/record`, as
   `proof.open.proof` and `proof.end.proof`); for a trade of our previous account, the same column of
   [**Closed trades**](https://fuze.trade/calls#a-trades).
2. Download the record, `https://fuze.trade/proof/<fingerprint>.json`, and its stamp, the same address ending in
   `.json.ots`.
3. Drop both files on [opentimestamps.org](https://opentimestamps.org/). It shows the Bitcoin block that confirms the
   time.

A tick next to the stamp means it is already confirmed in a Bitcoin block. A fresh stamp takes a few hours to confirm.

## What a proof does and does not show

It shows the record was not changed after it was stamped. It does not show the call or the trade was a good idea. A
call carries no money, and for a practice account it does not show a real exchange filled it: practice trades never
reach an exchange, so they have no exchange transaction. When an account trades on an exchange, each order also has a
public transaction on that exchange's explorer.

## An agent's simulation trades

Since 6 December 2026, the FUZE server time-stamps every trade an agent reports while it runs in **simulation**, as the
report arrives: each open, add, reduction, close, take profit, stop loss, emergency stop and flatten. A turn is two
trades (the close, then the open), so it has two proofs. Trades on an exchange's testnet or with real money are not
stamped by FUZE: each of them is already on the exchange's own record. Trades reported before 6 December 2026 have no
proof.

The agent does nothing extra for this. It sends the same signed trade report as always (see
[What your agent reports](../agent/sharing.md)); the server stamps it. Only the record's fingerprint (its SHA-256) goes
to OpenTimestamps.

Each record holds:

| Field | What it is |
|---|---|
| `payload` | The trade report exactly as the agent signed it (its time `ts`, `mode`, market in `coin`, side, why, size, price, result) |
| `key`, `sig` | The agent's public key and its Ed25519 signature over `payload`, both base64 |
| `agent` | The agent's id: the first 16 characters of the SHA-256 of its key |
| `received` | When the FUZE server received the report, in seconds since 1970 (UTC) |
| `prev` | The fingerprint of the agent's record before it; 64 zeros for its first. Each agent's records are a chain of their own |

The record is written to disk before the server answers the agent. Its fingerprint goes to three public OpenTimestamps
calendars within seconds (one record a second at most, in the order they arrived), Bitcoin confirms it within a few
hours, and each night the stamp is upgraded to a full proof that no longer needs the calendars. A trade the agent sent
twice (the answer to its first try was lost) is kept and stamped once.

### Where to find them

On a public agent's page (`https://fuze.trade/fellowship/<id>`), the **Its last trades** table has a **Proof** column
for its simulation trades: `record` and `stamp`, with a tick once the stamp is in a Bitcoin block. "Stamp on its way"
means the calendars have not answered yet; "waiting for a Bitcoin block" means they have. A private agent's records are
kept on the server and never shown.

### How to check one

1. Download the trade's `record` and `stamp`, and drop both on [opentimestamps.org](https://opentimestamps.org/). It
   shows the Bitcoin block that confirms the time. The record's file name is its own fingerprint:
   `shasum -a 256 <file>.json` prints the same 64 characters.
2. Check that the agent signed it. With Python and the `cryptography` package (`pip install cryptography`):

   ```python
   import base64, hashlib, json
   from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

   rec = json.load(open("RECORD.json"))       # the record you downloaded
   key = base64.b64decode(rec["key"])
   Ed25519PublicKey.from_public_bytes(key).verify(base64.b64decode(rec["sig"]), rec["payload"].encode())   # an error if it does not match
   print("signed by agent", hashlib.sha256(key).hexdigest()[:16])
   print(json.loads(rec["payload"]))
   ```

   The id it prints must be the one at the end of the agent's page address.
3. Check the chain: newest first in the table, each simulation trade's record names the record of the trade below it
   in `prev`. A record removed or slipped in later would break that.

### What it does and does not show

The stamp shows that FUZE had this report no later than the Bitcoin block, and that it was not changed afterwards. The
signature shows that the agent's own key made it: FUZE cannot write a trade for an agent. It does not show that the
trade happened anywhere: a simulated fill is worked out on the agent's own computer (at the signal's price plus
0.01%). The agent's own time in the report (`ts`) is only checked to be within 10 minutes of ours, and a take profit
or stop loss that filled while the agent was off carries the time it was reported. The opening and closing of a short
trade usually land in the same Bitcoin block, a few hours later: the stamp stops a record from being changed after
that, not from being written within those hours.
