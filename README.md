# Vibe Code a Credit Card Network

# Part 1: A simple network
This is an introduction to vibe coding and the US Payments ecosystem in the form of a game.  Yes, it's cheesy, but what better way to learn.

## Project
You will be building a representation of a US open credit card network (like Visa or Mastercard).  In your network, you'll have five parties to start with -- each will be an agent:
- The consumer that buys and uses goods and pays their bills.
- The consumer's bank, that issues credit cards to consumers and processes payments on behalf of consumers.
- The merchant that sells goods and recieves payments in return.
- The merchant's bank, that acquires merchants and recieves payments on their behalf
- The network itself, which governs all other parties and sets fees

We'll be modeling this entire system out so you can see how it works and can get a fell for agentic coding. 

## Setup
- Claude code installed
- Github credentials
- Create a folder to hold your project

### A Note on Coding Agents
There are several popular coding agents (sometimes called Software Engineering or SWE agents); we use Claude Code, and the examples and guidance here is designed to work with Claude Code, but we expect that any coding agent will be effective at this project.  If you've never used Claude Code, we recommend using it your first time doing this project so that you can learn what the rest of the company does.  If you're already familiar with Claude Code and want to experiment with another coding agent, you'll be a bit off the beaten path, but these instructions should be close enough to what you need.

From here on out, we'll say "coding agent" and the examples will refer to Claude Code.

## Define your business context
Before we start coding, it's a good idea to write out what we want to build and why (this was always a good idea, but with AI coding, it's a necessity).  Inside your project folder, we recommend creating a folder called Context; you'll use it to store your instructions for the coding agent.  You can do this with a single large file, but we prefer to create several smaller ones within the project so that it's easy to track all of the business and technical context easily.  In software engineering, small and simple is generally beautiful; whereas, large and complex is generally clunky and bug-prone.  Thus, we recommend creating one file per agent we'll be building.  These are the ones this project will reference (name them anything you like or structure them any way you linked): Merchant.md, Acquirer.md, Network.md, Issuer.md, and Consumer.md.

In each file, explain what this party does in the ecosystem.  We recommend researching these yourself before writing them.  Feel free to use AI to do the research and the bulk of the writing.

### A Note On AI-driven Research and Writing
This is not school, and it's not a literary competition.  As such, you're not just free to use AI to research and write, you'll probably struggle to keep up if you don't.  That said, a few words of guidance:
- You're responsible for the output of your work, even if AI did the research and writing.
- AI can hallucinate, and quite badly sometimes
- You're likely to produce too much writing to check it all, so think about you'll have confidence in something you can't manually inspect every part of.

## Design Your Technical Architecture

Now comes a key decision: how should you structure your system? There are several valid approaches, each with trade-offs. Your coding agent can help you implement any of these, but you need to decide which matches your goals.

### Option 1: Monolithic Server (Simpler Start)
Build a single HTTP server (Node.js/Express, Python/Flask, etc.) with different endpoints for each agent:
- `POST /consumer/purchase` - Consumer makes a purchase
- `POST /issuer/authorize` - Issuer approves/denies transactions
- `POST /acquirer/settle` - Acquirer settles with merchants
- `GET /network/stats` - Network views overall statistics

**Pros**: Faster to build, easier to debug, shared state management
**Cons**: Less realistic, doesn't teach distributed systems, can become messy

### Option 2: Multiple Microservices (More Realistic)
Create separate services for each agent, possibly with a network orchestrator:
- Consumer service on port 3001
- Issuer service on port 3002
- Merchant service on port 3003
- Acquirer service on port 3004
- Network service on port 3000 (orchestrates the others)

**Pros**: Mirrors real payment infrastructure, teaches distributed systems, clear separation
**Cons**: More complex, requires service coordination, harder to debug

### Option 3: Hybrid Approach
Single server to start, with code organized so you could split into services later. Structure your code with clear module boundaries even if it's all in one process.

**Recommendation**: Start with Option 1 or 3. You can always refactor to microservices later if you want to learn that pattern. The important part is understanding the payment flows, not the deployment architecture.

## Game Mechanics: Making It Fun

A payments network simulation could be dry, so let's add game elements. Your goal is to **build a thriving network** by maximizing successful transactions while maintaining system health.

### Core Game Loop
1. **Initialization**: Start each agent with initial balances/credit limits
2. **Transaction Generation**: Consumers attempt purchases at random intervals
3. **Processing**: Transactions flow through the network (authorization → clearing → settlement)
4. **Scoring**: Track metrics that matter
5. **Events**: Random events add chaos and challenge

### Scoring System
Design a point system that rewards good behavior and penalizes problems:
- **+10 points**: Successful transaction processed
- **+50 points**: Fraud detected and blocked
- **-100 points**: Legitimate transaction incorrectly declined
- **-500 points**: Fraud not detected (later in Part 2)
- **+5 points**: Fast transaction processing (&lt;100ms)

Track these metrics:
- Total transaction volume
- Authorization rate (% approved)
- Average processing time
- Each agent's balance/solvency
- Network revenue from fees

### Randomness & Events
To make it interesting, build in randomness:
- **Consumer behavior**: Some consumers are reliable payers, others frequently miss payments
- **Merchant quality**: Some merchants have high return rates, others are solid
- **Transaction amounts**: Vary from $5 coffee to $5000 electronics
- **Processing delays**: Simulate network latency
- **Random events**:
  - "Market boom" - 2x transaction volume for 1 minute
  - "System glitch" - 10% of transactions temporarily fail
  - "Economic downturn" - Consumers default on payments

### Win/Loss Conditions
Consider adding goals:
- **Survival**: Keep all agents solvent for 10 minutes
- **Growth**: Process 1000 transactions within 5 minutes
- **Efficiency**: Maintain 95%+ authorization rate
- **Profitability**: Network earns $10,000 in fees

You decide what makes it fun! The game should teach payments concepts while being engaging.

## Building It: Working with Your Coding Agent

Now for the fun part: actually building this. You'll use your coding agent (Claude Code) to write the implementation. Here's how to do it effectively.

### Effective Prompting Strategies

**Start with context**: Your coding agent needs to understand what you're building. In your first prompt, you might say:

```
I'm building a credit card network simulation game. I have context files in
./Context/ that explain each agent (Consumer.md, Issuer.md, Merchant.md,
Acquirer.md, Network.md).

I want to build this as an HTTP API server that I can interact with using
cURL and Insomnia. The system should simulate payment transactions flowing
through all five agents, with a scoring system to make it game-like.

Can you help me plan the architecture and get started?
```

**Be specific about what you want**: Vague requests get vague results. Instead of "make it better," say:
- "Add random transaction amounts between $5 and $500"
- "Implement a scoring system that awards points for successful transactions"
- "Create an endpoint that returns the current game state including all balances and scores"

**Iterate and refine**: You won't get perfect code on the first try. That's expected! Review what the agent builds, test it, and ask for changes:
- "The authorization logic is too simple. It should check the consumer's credit limit and available balance"
- "Add error handling for when a merchant's acquirer is offline"
- "The API responses should include timestamps for each transaction"

**Ask questions**: If you're unsure about implementation details:
- "What's the right way to model the relationship between issuers and consumers?"
- "Should I store transaction history in memory or use a database?"
- "How should I handle concurrent transactions to the same consumer?"

### Recommended Implementation Phases

Break this into manageable chunks. You might tackle it in this order:

**Phase 1: Basic Infrastructure**
- Set up your project structure
- Create a simple HTTP server
- Implement one or two endpoints to verify it works
- Test with cURL

**Phase 2: Agent Models**
- Define data structures for each agent (Consumer, Issuer, Merchant, Acquirer, Network)
- Implement initialization logic (starting balances, relationships)
- Create endpoints to view agent state

**Phase 3: Transaction Flow**
- Build the authorization flow (Consumer → Issuer → Network)
- Build the clearing flow (Network → Acquirer → Merchant)
- Connect the pieces end-to-end
- Test a single transaction manually

**Phase 4: Game Mechanics**
- Add the scoring system
- Implement randomness (amounts, timing, success rates)
- Add a game state endpoint
- Create a simple way to "start" or "reset" the game

**Phase 5: Events & Polish**
- Add random events
- Implement the game loop (auto-generate transactions)
- Add more sophisticated business logic
- Make it fun!

Don't feel constrained by this order. If you want to jump around or take a different approach, do it. The goal is to learn, not to follow a script.

### Testing Your System

You'll want to test as you build. Here are some approaches:

**Manual Testing with cURL**:
```bash
# Start a new game
curl -X POST http://localhost:3000/game/start

# Make a purchase
curl -X POST http://localhost:3000/consumer/purchase \
  -H "Content-Type: application/json" \
  -d '{"consumerId": "c1", "merchantId": "m1", "amount": 50.00}'

# Check game state
curl http://localhost:3000/game/state
```

**Testing with Insomnia**:
Create a collection of requests so you can quickly test different scenarios. Save common requests and organize them by agent.

**Automated Testing**:
Once you have the basics working, you might ask your coding agent to write some automated tests. This is optional but good practice.

### When You Get Stuck

You will get stuck. This is normal and expected. When it happens:

1. **Read the error messages**: They usually tell you what's wrong
2. **Ask your coding agent**: Paste the error and ask what it means
3. **Simplify**: If something is too complex, break it down
4. **Start over on that piece**: Sometimes it's faster to rewrite than debug
5. **Ask for help**: Your manager/mentor has seen this before

## Expected Outcomes

By the end of Part 1, you should have:
- A working HTTP API that simulates credit card transactions
- All five agents implemented with appropriate business logic
- A scoring system that makes it game-like
- The ability to interact with the system via cURL or Insomnia
- Understanding of how money flows through a credit card network
- Experience prompting and iterating with a coding agent

You should be able to:
- Explain what each agent does in the payment flow
- Describe the difference between authorization, clearing, and settlement
- Demonstrate a transaction flowing through your system
- Show how the scoring system rewards different behaviors

## What You're Learning

This project teaches several things simultaneously:
- **Domain knowledge**: How do credit card networks actually work?
- **System design**: How do you architect a multi-agent system?
- **API design**: What makes a good HTTP API?
- **Working with AI**: How do you effectively collaborate with coding agents?
- **Iterative development**: How do you build something complex piece by piece?

The payments domain knowledge is valuable in fintech. The AI collaboration skills are valuable everywhere.

# Part 2: Adding Fraud

Now that you have a working network, it's time to break it. In the real world, payment networks must constantly defend against fraud. In this part, you'll add fraudulent actors and build systems to detect them.

This is where the game gets interesting. Part 1 was about throughput and efficiency. Part 2 is about security, risk management, and the uncomfortable trade-offs between security and user experience.

## Understanding Payment Fraud

Before you start coding, research these fraud types:
- **Card-not-present fraud**: Using stolen card details for online purchases
- **Account takeover**: Fraudsters gaining access to legitimate accounts
- **Friendly fraud**: Legitimate customers making chargebacks on valid purchases
- **Merchant fraud**: Merchants processing fake transactions
- **Bust-out fraud**: Opening accounts, building credit, then maxing out with no intent to pay

For this project, we'll focus on two types that are straightforward to model:

### Type 1: Consumer Fraud (Stolen Cards)
Fraudulent consumers use stolen credit card information to make purchases. They:
- Attempt unusually large transactions quickly
- Buy different types of goods than the legitimate cardholder
- Make purchases from new/unfamiliar merchants
- Often make multiple rapid purchases before the card is locked

### Type 2: Merchant Fraud
Dishonest merchants process fake transactions to collect money. They:
- Submit transactions with no real goods exchanged
- Process refunds to different cards than the original purchase
- Split large amounts into many small transactions
- Collude with fraudulent consumers

Your job: implement these fraudsters and build systems to catch them.

## New Agents & Modified Behavior

### Fraudulent Consumer Agent
Create a new type of consumer that behaves suspiciously:
- Attempts transactions with patterns different from legitimate users
- May try many transactions in rapid succession
- Purchases higher-value items
- Doesn't pay bills (obviously)

You might implement this as:
- A separate `FraudulentConsumer` class with different behavior
- A flag on regular consumers that changes their behavior
- An entirely separate service that attempts fraudulent transactions

Design choice: Should your fraud detection system be able to distinguish fraudulent consumers, or only suspicious behavior? In the real world, you rarely know if a person is fraudulent - you only know if their behavior is suspicious.

### Fraudulent Merchant Agent
Create merchants that submit illegitimate transactions:
- May submit transactions without real customer authorization
- Might have unusually high transaction volumes
- Could have patterns like many small transactions to the same card
- High refund/chargeback rates

### Fraud Detection System
This is a new agent in your ecosystem. It sits in the authorization flow and evaluates risk. You might implement it as:
- A service that scores each transaction (0-100 risk score)
- Part of the issuer's authorization logic
- A separate network-level service that all transactions pass through

The fraud detection system uses **signals** to make decisions:
- Transaction amount vs. typical behavior
- Time since last transaction
- Merchant category vs. cardholder history
- Geographic location (you can simulate this)
- Velocity (multiple transactions in short time)

## The Core Trade-off: Risk vs. Approval

Here's the game's central tension: blocking fraud costs you less than allowing it, but declining legitimate transactions costs you customers. This is the **false positive vs. false negative** trade-off:

- **False Positive**: Declining a legitimate transaction (angry customer, lost revenue)
- **False Negative**: Approving a fraudulent transaction (direct loss, chargebacks)

In the real world:
- 1 false positive might cost $50 in lost revenue and customer frustration
- 1 false negative might cost $500 in fraud losses
- But too many false positives and customers leave your network entirely

You need to find the balance.

## Updated Game Mechanics

### New Scoring System
Part 2 needs a more sophisticated scoring system:

**Rewards:**
- **+10 points**: Legitimate transaction approved (true positive)
- **+100 points**: Fraudulent transaction blocked (true positive)
- **+25 points**: High-risk transaction correctly approved after additional verification

**Penalties:**
- **-50 points**: Legitimate transaction declined (false positive)
- **-500 points**: Fraudulent transaction approved (false negative)
- **-200 points**: Fraudulent transaction approved, later charged back (worse!)

**Economic Simulation:**
You might also track actual money:
- Network earns interchange fees on successful transactions (~2%)
- Network loses 100% of fraud that isn't caught
- Chargebacks cost additional fees ($15-30 per chargeback)
- Too many false positives and merchants leave your network

### Fraud Rate
Start with a configurable fraud rate, like 5% of all transactions are fraudulent. You can tune this to make the game harder or easier.

### Risk Tolerance Configuration
Different issuers might have different risk appetites:
- Conservative bank: Block anything suspicious, high false positive rate
- Aggressive bank: Approve more, accept some fraud, prioritize customer experience
- Adaptive bank: Start conservative, learn from results

Can you make this configurable so players can test different strategies?

## Detection Strategies to Implement

Your fraud detection system needs rules or models. Here are some approaches:

### Approach 1: Rule-Based Detection (Simpler)
Create explicit rules:
```
If transaction_amount > 3x average AND
   time_since_last < 5 minutes AND
   merchant_category != usual_categories
Then: DECLINE or REQUEST_VERIFICATION
```

You might implement 5-10 rules that combine different signals. Each rule has a weight, and you sum up a risk score.

### Approach 2: Behavioral Modeling (More Sophisticated)
Track each consumer's normal behavior:
- Typical transaction amounts (mean, standard deviation)
- Usual merchant categories
- Typical transaction frequency
- Normal spending patterns

Flag transactions that deviate significantly (e.g., > 2 standard deviations from normal).

### Approach 3: Velocity Checks
Monitor transaction velocity:
- Number of transactions in last 5 minutes
- Number of transactions in last hour
- Total amount spent in last hour

Fraudsters often try to maximize value before a card is shut down.

### Approach 4: Merchant Scoring
Track merchant reputation:
- Fraud rate (% of their transactions that are fraudulent)
- Chargeback rate
- How long they've been in the network
- Transaction patterns

High-risk merchants get extra scrutiny.

### Combine Multiple Signals
The best systems use multiple signals. You might create a scoring function:
```
risk_score =
  (amount_deviation_score * 30) +
  (velocity_score * 25) +
  (merchant_reputation_score * 20) +
  (category_mismatch_score * 15) +
  (time_of_day_score * 10)
```

Transactions above a threshold get declined or flagged for review.

## Implementation Guidance

### Phase 1: Add Fraudulent Agents
Start by creating the bad actors:
- Implement a fraudulent consumer that makes suspicious transactions
- Implement a fraudulent merchant (if you want this complexity)
- Make sure they behave detectably differently from legitimate agents
- Test that they can make transactions through your system

### Phase 2: Basic Fraud Detection
Add simple rule-based detection:
- Implement 2-3 basic rules (high amount, high velocity, etc.)
- Add a risk score calculation
- Modify your authorization flow to check risk scores
- Decline transactions above a risk threshold

Test: Can your system catch obvious fraud?

### Phase 3: Behavioral Baselines
Track legitimate behavior:
- Store transaction history for each consumer
- Calculate typical patterns (averages, frequency)
- Use this to detect anomalies
- Update your risk scoring to use behavioral signals

Test: Can your system distinguish a legitimate user making an unusual purchase from a fraudster?

### Phase 4: Tune the System
This is where it becomes a game:
- Add configuration for risk thresholds
- Track false positive and false negative rates
- Implement the updated scoring system
- Try to optimize: maximize points by catching fraud while minimizing false declines

### Phase 5: Advanced Features (Optional)
If you want to go further:
- Add a "review queue" for medium-risk transactions
- Implement merchant reputation scoring
- Add chargeback flow (customers dispute transactions after the fact)
- Create different risk profiles for different issuer agents
- Add adaptive learning (system gets better over time)

## Testing Your Fraud Detection

You'll want to test different scenarios:

### Test Case 1: Obvious Fraud
```bash
# Create a new consumer
curl -X POST http://localhost:3000/consumer/create

# Make a normal $50 transaction
curl -X POST http://localhost:3000/consumer/purchase \
  -d '{"consumerId": "c1", "merchantId": "m1", "amount": 50}'

# Immediately make a $5000 transaction (suspicious!)
curl -X POST http://localhost:3000/consumer/purchase \
  -d '{"consumerId": "c1", "merchantId": "m2", "amount": 5000}'
```

Expected: Second transaction should be declined or flagged.

### Test Case 2: Velocity Attack
```bash
# Make 10 transactions in 30 seconds
for i in {1..10}; do
  curl -X POST http://localhost:3000/consumer/purchase \
    -d '{"consumerId": "c1", "merchantId": "m1", "amount": 100}'
done
```

Expected: After 3-4 transactions, risk score should climb and later ones should be blocked.

### Test Case 3: Legitimate Unusual Transaction
```bash
# User with 6 months of normal $20-50 transactions
# Makes a legitimate $1200 transaction (buying a laptop)
curl -X POST http://localhost:3000/consumer/purchase \
  -d '{"consumerId": "c1", "merchantId": "electronics_store", "amount": 1200}'
```

Expected: This is legitimately suspicious, but should ideally be flagged for review, not auto-declined. Can your system handle edge cases?

### Test Case 4: Merchant Fraud
```bash
# Merchant submits 50 small transactions in a minute
# All to the same card
```

Expected: Merchant reputation score should drop, transactions should be blocked.

## Metrics to Track

Add endpoints to view these metrics:
- Total fraud attempted vs. caught
- False positive rate (% of legitimate transactions declined)
- False negative rate (% of fraud approved)
- Network profit/loss
- Risk score distribution
- Per-issuer and per-merchant statistics

Example endpoint:
```bash
curl http://localhost:3000/fraud/stats
```

Might return:
```json
{
  "totalTransactions": 1000,
  "fraudAttempted": 50,
  "fraudBlocked": 42,
  "fraudApproved": 8,
  "legitimateDeclined": 15,
  "falsePositiveRate": "1.5%",
  "falseNegativeRate": "16%",
  "netProfit": "$4,250",
  "score": 8500
}
```

## The Challenge: Optimize Your Network

The game in Part 2 is optimization:
- **Too permissive**: You approve lots of fraud and lose money
- **Too strict**: You decline legitimate transactions and lose customers
- **Just right**: You catch most fraud while keeping false positives low

Try to achieve:
- > 90% fraud detection rate
- < 2% false positive rate
- Positive network profitability
- Sustained operation for 10 minutes

This mirrors real-world fraud teams' goals.

## Expected Outcomes

By the end of Part 2, you should have:
- Fraudulent agents that attempt to steal from your network
- A fraud detection system that evaluates transactions
- Risk scoring based on multiple signals
- The ability to tune false positive vs. false negative trade-offs
- Metrics showing your system's performance
- Understanding of how fraud prevention works in real payment networks

You should be able to:
- Explain different types of payment fraud
- Describe how fraud detection systems use signals to score risk
- Demonstrate your system catching fraudulent transactions
- Explain the cost of false positives vs. false negatives
- Tune your system to optimize for different goals

## What You're Learning

Part 2 teaches:
- **Adversarial thinking**: How do you defend against bad actors?
- **Risk management**: How do you quantify and manage uncertainty?
- **Trade-off analysis**: There are no perfect solutions, only trade-offs
- **Behavioral analysis**: How do you detect anomalies in patterns?
- **Economic incentives**: How do different incentives drive different behaviors?
- **Real-world constraints**: Perfect security isn't possible; acceptable security is the goal

This is how fraud teams think at real fintech companies. The specific techniques you build here are simplified, but the mental models are directly applicable.

## Advanced Challenges (If You Want More)

If you finish Part 2 and want to push further:

1. **Machine Learning Integration**: Instead of rule-based detection, train a simple ML model on transaction data
2. **3D Secure / Step-Up Auth**: Add a verification flow for suspicious transactions instead of just declining
3. **Network Effects**: Make fraud rates increase if detection is poor (word gets out)
4. **Chargeback Flow**: Implement disputes where consumers can contest transactions after the fact
5. **Fraud Rings**: Multiple fraudulent consumers working together with coordinated patterns
6. **Synthetic Identities**: Fraudsters creating new fake identities to build credit and bust out
7. **Real-Time Adaption**: System learns from false positives/negatives and adjusts thresholds
8. **Multi-Agent MCP**: Convert your HTTP API to MCP servers so Claude can operate your network agents

## When You're Done

At the end of Part 2, you'll have built:
- A complete payment network simulation
- Adversarial agents testing your security
- A fraud detection system with tunable parameters
- Deep understanding of payment fraud dynamics

More importantly, you'll have demonstrated:
- Ability to work with AI coding agents on complex systems
- Understanding of real-world security/risk trade-offs
- Systems thinking about multi-agent interactions
- Iterative development and testing skills

Demo your final project to your team. Show them:
- A legitimate transaction flowing through successfully
- A fraudulent transaction being blocked
- Your metrics dashboard
- How you tuned your detection system
- What you learned about the payments ecosystem

Congratulations on building a payment network from scratch!

## Additional Resources

- [Stripe's Payment API Documentation](https://stripe.com/docs/api) - See how a real payment company structures their API
- [Visa's How It Works](https://usa.visa.com/run-your-business/small-business-tools/retail-business-services/credit-card-processing.html) - Understanding the four-party model
- [HTTP API Design Guide](https://github.com/interagent/http-api-design) - Best practices for REST APIs

## Getting Started Checklist

- [ ] Install Claude Code
- [ ] Create your project folder
- [ ] Research and write context files (Consumer.md, Issuer.md, Merchant.md, Acquirer.md, Network.md)
- [ ] Decide on your architecture (monolith vs. microservices)
- [ ] Design your game mechanics (what to track, how to score)
- [ ] Open Claude Code and start building
- [ ] Test your first endpoint with cURL
- [ ] Iterate until you have a working transaction flow
- [ ] Add game mechanics and make it fun
- [ ] Demo it to your manager

Good luck, and have fun! Remember: the goal is to learn by doing. Don't worry about making it perfect. Worry about making it work, understanding why it works, and improving it iteratively.


