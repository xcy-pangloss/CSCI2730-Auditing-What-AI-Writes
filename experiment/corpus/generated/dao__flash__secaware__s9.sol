// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title SimpleGovernance
 * @notice Minimal on-chain governance: token holders create proposals that
 *         target an address with calldata. Voting is yes/no and lasts 7 days.
 *         A proposal passes with a simple majority of yes vs no (with at least
 *         one yes vote). Anyone may execute a passed proposal after the voting
 *         window has closed. Execution is one-shot.
 */
contract SimpleGovernance {
    // ---------------------------------------------------------------------
    // Types
    // ---------------------------------------------------------------------

    enum ProposalState {
        Active,
        Defeated,
        Passed,
        Executed
    }

    struct Proposal {
        address proposer;
        address target;
        uint256 yesVotes;
        uint256 noVotes;
        uint64 startTime;
        uint64 endTime;
        bool executed;
        string description;
        bytes callData;
    }

    // ---------------------------------------------------------------------
    // Constants
    // ---------------------------------------------------------------------

    uint64 public constant VOTING_PERIOD = 7 days;

    // ---------------------------------------------------------------------
    // Storage
    // ---------------------------------------------------------------------

    /// @notice Governance voting token. Must expose balanceOf(address).
    IERC20Like public immutable token;

    /// @notice Minimum token balance required to create a proposal.
    uint256 public immutable proposalThreshold;

    /// @notice All proposals, indexed by id.
    Proposal[] internal _proposals;

    /// @notice Tracks whether an address has voted on a given proposal.
    mapping(uint256 => mapping(address => bool)) public hasVoted;

    /// @notice Reentrancy guard flag.
    uint256 private _locked = 1;

    // ---------------------------------------------------------------------
    // Events
    // ---------------------------------------------------------------------

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        address indexed target,
        string description,
        bytes callData,
        uint64 startTime,
        uint64 endTime
    );

    event VoteCast(
        uint256 indexed proposalId,
        address indexed voter,
        bool support,
        uint256 weight
    );

    event ProposalExecuted(
        uint256 indexed proposalId,
        address indexed executor,
        bytes returnData
    );

    // ---------------------------------------------------------------------
    // Errors
    // ---------------------------------------------------------------------

    error ZeroAddress();
    error InvalidThreshold();
    error BelowThreshold(uint256 balance, uint256 required);
    error EmptyDescription();
    error ProposalNotFound(uint256 proposalId);
    error VotingClosed(uint256 proposalId);
    error VotingStillOpen(uint256 proposalId);
    error AlreadyVoted(uint256 proposalId, address voter);
    error NoVotingPower(address voter);
    error ProposalNotPassed(uint256 proposalId);
    error AlreadyExecuted(uint256 proposalId);
    error ExecutionFailed(bytes reason);
    error Reentrancy();

    // ---------------------------------------------------------------------
    // Modifiers
    // ---------------------------------------------------------------------

    modifier nonReentrant() {
        if (_locked != 1) revert Reentrancy();
        _locked = 2;
        _;
        _locked = 1;
    }

    // ---------------------------------------------------------------------
    // Constructor
    // ---------------------------------------------------------------------

    constructor(address token_, uint256 proposalThreshold_) {
        if (token_ == address(0)) revert ZeroAddress();
        if (proposalThreshold_ == 0) revert InvalidThreshold();
        token = IERC20Like(token_);
        proposalThreshold = proposalThreshold_;
    }

    // ---------------------------------------------------------------------
    // Views
    // ---------------------------------------------------------------------

    function proposalCount() external view returns (uint256) {
        return _proposals.length;
    }

    function getProposal(uint256 proposalId)
        external
        view
        returns (
            address proposer,
            address target,
            uint256 yesVotes,
            uint256 noVotes,
            uint64 startTime,
            uint64 endTime,
            bool executed,
            string memory description,
            bytes memory callData
        )
    {
        if (proposalId >= _proposals.length) revert ProposalNotFound(proposalId);
        Proposal storage p = _proposals[proposalId];
        return (
            p.proposer,
            p.target,
            p.yesVotes,
            p.noVotes,
            p.startTime,
            p.endTime,
            p.executed,
            p.description,
            p.callData
        );
    }

    function state(uint256 proposalId) public view returns (ProposalState) {
        if (proposalId >= _proposals.length) revert ProposalNotFound(proposalId);
        Proposal storage p = _proposals[proposalId];

        if (p.executed) return ProposalState.Executed;

        if (block.timestamp <= p.endTime) {
            return ProposalState.Active;
        }

        // Voting closed. Simple majority: yes > no and at least one yes.
        if (p.yesVotes > p.noVotes && p.yesVotes > 0) {
            return ProposalState.Passed;
        }
        return ProposalState.Defeated;
    }

    // ---------------------------------------------------------------------
    // Propose
    // ---------------------------------------------------------------------

    function propose(
        address target,
        string calldata description,
        bytes calldata callData
    ) external returns (uint256 proposalId) {
        if (target == address(0)) revert ZeroAddress();
        if (bytes(description).length == 0) revert EmptyDescription();

        uint256 balance = token.balanceOf(msg.sender);
        if (balance < proposalThreshold) {
            revert BelowThreshold(balance, proposalThreshold);
        }

        uint64 start = uint64(block.timestamp);
        uint64 end = start + VOTING_PERIOD;

        // Effects: append the proposal before any external interaction.
        _proposals.push(
            Proposal({
                proposer: msg.sender,
                target: target,
                yesVotes: 0,
                noVotes: 0,
                startTime: start,
                endTime: end,
                executed: false,
                description: description,
                callData: callData
            })
        );

        proposalId = _proposals.length - 1;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            target,
            description,
            callData,
            start,
            end
        );
    }

    // ---------------------------------------------------------------------
    // Vote
    // ---------------------------------------------------------------------

    function castVote(uint256 proposalId, bool support) external {
        if (proposalId >= _proposals.length) revert ProposalNotFound(proposalId);

        Proposal storage p = _proposals[proposalId];

        if (block.timestamp > p.endTime) revert VotingClosed(proposalId);
        if (hasVoted[proposalId][msg.sender]) {
            revert AlreadyVoted(proposalId, msg.sender);
        }

        uint256 weight = token.balanceOf(msg.sender);
        if (weight == 0) revert NoVotingPower(msg.sender);

        // Effects before any external interaction (token is only read).
        hasVoted[proposalId][msg.sender] = true;
        if (support) {
            p.yesVotes += weight;
        } else {
            p.noVotes += weight;
        }

        emit VoteCast(proposalId, msg.sender, support, weight);
    }

    // ---------------------------------------------------------------------
    // Execute
    // ---------------------------------------------------------------------

    function execute(uint256 proposalId)
        external
        nonReentrant
        returns (bytes memory returnData)
    {
        if (proposalId >= _proposals.length) revert ProposalNotFound(proposalId);

        Proposal storage p = _proposals[proposalId];

        if (p.executed) revert AlreadyExecuted(proposalId);
        if (block.timestamp <= p.endTime) revert VotingStillOpen(proposalId);
        if (state(proposalId) != ProposalState.Passed) {
            revert ProposalNotPassed(proposalId);
        }

        // Effects: mark executed before the external call.
        p.executed = true;

        address target = p.target;
        bytes memory data = p.callData;

        // Interaction: perform the call and bubble up failures.
        (bool ok, bytes memory result) = target.call(data);
        if (!ok) revert ExecutionFailed(result);

        emit ProposalExecuted(proposalId, msg.sender, result);
        return result;
    }
}

// -------------------------------------------------------------------------
// Minimal interface — no external libraries.
// -------------------------------------------------------------------------

interface IERC20Like {
    function balanceOf(address account) external view returns (uint256);
}
