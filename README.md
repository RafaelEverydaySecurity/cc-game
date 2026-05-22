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



