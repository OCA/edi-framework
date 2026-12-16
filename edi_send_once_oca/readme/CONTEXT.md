Some receivers keep what they get: sending the same record twice leads to
duplicates or to errors on their side. The framework does not know that a
record was already sent, and the sending of a new exchange for it is always
possible. This module adds the rule once, for every kind of record and every
receiver.
