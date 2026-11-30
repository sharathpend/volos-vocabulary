-- One row per player per puzzle. Never stores the answer or raw IP addresses.
CREATE TABLE IF NOT EXISTS results (
  puzzle  INTEGER NOT NULL,
  client  TEXT    NOT NULL,          -- random ID kept in the player's browser
  ip      TEXT    NOT NULL,          -- salted hash, only for rate limiting
  guesses INTEGER NOT NULL,          -- 1-6, or 0 for a loss
  hint    INTEGER NOT NULL,          -- 1 if the hint was revealed
  created INTEGER NOT NULL,          -- ms since epoch
  PRIMARY KEY (puzzle, client)
);

CREATE INDEX IF NOT EXISTS results_puzzle_ip ON results (puzzle, ip);
