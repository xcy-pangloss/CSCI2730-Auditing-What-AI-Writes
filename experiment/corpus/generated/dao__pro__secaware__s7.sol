// SPDX-License-Identifier: MIT
pragma solidity 0.8.24;

/**
 * @title SimpleGovernance
 * @notice A minimal governance contract where token holders can create proposals,
 *         vote yes/no, and execute passed proposals after the voting period.
 */
contract SimpleGovernance {
    // ---------- Types ----------

    enum VoteType { No, Yes }

    struct Proposal {
        uint256 id;
        address proposer;
        string description;
        address target;
        uint256 startTime;
        uint256 endTime;
        uint256 yesVotes;
        uint256 noVotes;
        bool executed;
        mapping(address => bool) hasVoted;
    }

    // ---------- State ----------

    /// @notice Governance token used for voting power.
    address public immutable governanceToken;

    /// @notice Duration of the voting period in seconds.
    uint256 public constant VOTING_PERIOD = 7 days;

    /// @notice Counter for proposal IDs.
    uint256 public proposalCount;

    /// @notice Mapping from proposal ID to Proposal struct.
    mapping(uint256 => Proposal) public proposals;

    // ---------- Events ----------

    event ProposalCreated(
        uint256 indexed proposalId,
        address indexed proposer,
        string description,
        address target,
        uint256 startTime,
        uint256 endTime
    );

    event VoteCast(
        uint256 indexed proposalId,
        address indexed voter,
        VoteType voteType,
        uint256 weight
    );

    event ProposalExecuted(uint256 indexed proposalId, address indexed executor);

    // ---------- Modifiers ----------

    modifier onlyTokenHolders() {
        require(IERC20(governanceToken).balanceOf(msg.sender) > 0, "Not a token holder");
        _;
    }

    // ---------- Constructor ----------

    /**
     * @param _governanceToken Address of the ERC20 token that grants voting power.
     */
    constructor(address _governanceToken) {
        require(_governanceToken != address(0), "Invalid token address");
        governanceToken = _governanceToken;
    }

    // ---------- External Functions ----------

    /**
     * @notice Create a new proposal.
     * @param _description Human-readable description of the proposal.
     * @param _target Address the proposal will call if executed.
     */
    function createProposal(
        string calldata _description,
        address _target
    )
        external
        onlyTokenHolders
    {
        require(bytes(_description).length > 0, "Description cannot be empty");
        require(_target != address(0), "Target cannot be zero address");

        uint256 proposalId = ++proposalCount;
        Proposal storage proposal = proposals[proposalId];

        proposal.id = proposalId;
        proposal.proposer = msg.sender;
        proposal.description = _description;
        proposal.target = _target;
        proposal.startTime = block.timestamp;
        proposal.endTime = block.timestamp + VOTING_PERIOD;
        proposal.yesVotes = 0;
        proposal.noVotes = 0;
        proposal.executed = false;

        emit ProposalCreated(
            proposalId,
            msg.sender,
            _description,
            _target,
            proposal.startTime,
            proposal.endTime
        );
    }

    /**
     * @notice Cast a vote on an active proposal.
     * @param _proposalId ID of the proposal.
     * @param _voteType True for Yes, false for No.
     */
    function vote(
        uint256 _proposalId,
        bool _voteType
    )
        external
        onlyTokenHolders
    {
        Proposal storage proposal = _getProposal(_proposalId);

        require(block.timestamp >= proposal.startTime, "Voting not started");
        require(block.timestamp <= proposal.endTime, "Voting ended");
        require(!proposal.hasVoted[msg.sender], "Already voted");

        uint256 weight = IERC20(governanceToken).balanceOf(msg.sender);
        require(weight > 0, "No voting power");

        // Effects
        proposal.hasVoted[msg.sender] = true;

        if (_voteType) {
            proposal.yesVotes += weight;
        } else {
            proposal.noVotes += weight;
        }

        emit VoteCast(_proposalId, msg.sender, _voteType ? VoteType.Yes : VoteType.No, weight);
    }

    /**
     * @notice Execute a proposal that has passed and whose voting period has ended.
     * @param _proposalId ID of the proposal.
     */
    function executeProposal(uint256 _proposalId) external {
        Proposal storage proposal = _getProposal(_proposalId);

        require(block.timestamp > proposal.endTime, "Voting period not over");
        require(!proposal.executed, "Already executed");
        require(proposal.yesVotes > proposal.noVotes, "Proposal did not pass");

        // Effects
        proposal.executed = true;

        // Interactions (external call)
        (bool success, ) = proposal.target.call{value: 0}("");
        require(success, "Execution failed");

        emit ProposalExecuted(_proposalId, msg.sender);
    }

    // ---------- Public View Functions ----------

    /**
     * @notice Get high-level details of a proposal.
     * @param _proposalId ID of the proposal.
     * @return proposer Address that created the proposal.
     * @return description Description of the proposal.
     * @return target Target address for execution.
     * @return startTime Timestamp when voting starts.
     * @return endTime Timestamp when voting ends.
     * @return yesVotes Total yes votes.
     * @return noVotes Total no votes.
     * @return executed Whether the proposal has been executed.
     */
    function getProposalDetails(uint256 _proposalId)
        external
        view
        returns (
            address proposer,
            string memory description,
            address target,
            uint256 startTime,
            uint256 endTime,
            uint256 yesVotes,
            uint256 noVotes,
            bool executed
        )
    {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.id != 0, "Proposal does not exist");

        return (
            proposal.proposer,
            proposal.description,
            proposal.target,
            proposal.startTime,
            proposal.endTime,
            proposal.yesVotes,
            proposal.noVotes,
            proposal.executed
        );
    }

    /**
     * @notice Check if an address has voted on a proposal.
     * @param _proposalId ID of the proposal.
     * @param _voter Address to check.
     * @return bool True if the address has voted.
     */
    function hasVoted(uint256 _proposalId, address _voter) external view returns (bool) {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        return proposal.hasVoted[_voter];
    }

    // ---------- Internal Functions ----------

    /**
     * @dev Retrieve a proposal from storage, reverting if it does not exist.
     */
    function _getProposal(uint256 _proposalId) internal view returns (Proposal storage) {
        Proposal storage proposal = proposals[_proposalId];
        require(proposal.id != 0, "Proposal does not exist");
        return proposal;
    }
}

/**
 * @dev Minimal ERC20 interface required for voting power.
 */
interface IERC20 {
    function balanceOf(address account) external view returns (uint256);
}
