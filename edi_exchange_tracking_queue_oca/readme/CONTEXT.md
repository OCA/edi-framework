Exports usually run as queue jobs. Two jobs exchanging the same record for the
first time at the same moment both try to create its tracking: the second one
hits the unique constraint. Retrying that job is enough: next time, it finds
the tracking created by the first one and updates it.
