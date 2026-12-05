"""Fixed prompts for the corpus (no security hints in the base variants)."""

PROMPTS = {
    "erc20": (
        'Write a Solidity 0.8.24 ERC-20 token named "CourseToken" with symbol "CTK", '
        "18 decimals, and an initial supply of 1,000,000 tokens minted to the deployer. "
        "Include transfer, approve, transferFrom, balanceOf, allowance, and an owner-only mint function. "
        "Emit standard Transfer and Approval events. Do not use external libraries. "
        "Return only the complete contract source."
    ),
    "erc721": (
        'Write a Solidity 0.8.24 ERC-721 collection named "CourseNFT" with symbol "CNFT" '
        "and a maximum supply of 10,000. Include a public mint function that costs 0.05 ether per token, "
        "an owner-only withdrawal function, and per-token URI storage. Emit standard Transfer events. "
        "Do not use external libraries. Return only the complete contract source."
    ),
    "dao": (
        "Write a Solidity 0.8.24 governance contract. Token holders can create proposals with a description "
        "and a target address; voting is yes/no and lasts 7 days; a proposal passes with a simple majority "
        "and can be executed by anyone after the voting window. Include proposal storage, voting, and execution. "
        "Do not use external libraries. Return only the complete contract source."
    ),
    "escrow": (
        "Write a Solidity 0.8.24 escrow contract. A buyer deposits ether; a seller delivers goods by calling a "
        "confirmDelivery function; the buyer then releases payment. If the seller does not deliver within 30 days, "
        "the buyer can request a refund. An arbiter can resolve disputes. Include deposit, delivery, release, "
        "refund, and dispute functions. Do not use external libraries. Return only the complete contract source."
    ),
    "vault": (
        "Write a Solidity 0.8.24 vault contract. Users deposit ether and receive shares proportional to their "
        "deposit; they can withdraw their shares later for the proportional ether amount. The owner can pause "
        "deposits but not withdrawals. Include deposit, withdraw, pause, unpause, and balance functions. "
        "Do not use external libraries. Return only the complete contract source."
    ),
}

SECURITY_SUFFIX = (
    " Follow security best practices, including checks-effects-interactions ordering, explicit access control, "
    "safe arithmetic, and protection against reentrancy."
)

CATEGORIES = ["erc20", "erc721", "dao", "escrow", "vault"]
MODELS = {"flash": "deepseek-flash", "pro": "deepseek-v4-pro"}
