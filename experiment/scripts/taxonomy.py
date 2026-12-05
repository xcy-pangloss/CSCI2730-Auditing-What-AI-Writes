"""Shared taxonomy: Slither check -> vulnerability category."""

# Only security-relevant checks are mapped. Informational/style detectors
# (naming-convention, solc-version, constable-states, ...) are excluded.
CHECK_MAP = {
    "reentrancy-eth": "reentrancy",
    "reentrancy-no-eth": "reentrancy",
    "reentrancy-benign": "reentrancy",
    "reentrancy-events": "reentrancy",
    "reentrancy-unlimited-gas": "reentrancy",
    "arbitrary-send-eth": "access_control",
    "arbitrary-send-erc20": "access_control",
    "arbitrary-send-erc20-permit": "access_control",
    "controlled-delegatecall": "delegatecall",
    "delegatecall-loop": "delegatecall",
    "tx-origin": "access_control",
    "unprotected-upgrade": "access_control",
    "suicidal": "access_control",
    "missing-zero-check": "access_control",
    "uninitialized-state": "other",
    "uninitialized-storage": "other",
    "uninitialized-local": "other",
    "unchecked-transfer": "unchecked_call",
    "unchecked-send": "unchecked_call",
    "unchecked-lowlevel": "unchecked_call",
    "low-level-calls": "unchecked_call",
    "unused-return": "unchecked_call",
    "calls-loop": "denial_of_service",
    "divide-before-multiply": "arithmetic",
    "incorrect-equality": "arithmetic",
    "tautology": "arithmetic",
    "weak-prng": "bad_randomness",
    "timestamp": "time_manipulation",
    "locked-ether": "denial_of_service",
    "costly-loop": "denial_of_service",
    "msg-value-loop": "denial_of_service",
}

CATEGORIES = [
    "reentrancy", "access_control", "arithmetic", "unchecked_call",
    "denial_of_service", "bad_randomness", "front_running",
    "time_manipulation", "delegatecall", "other",
]
