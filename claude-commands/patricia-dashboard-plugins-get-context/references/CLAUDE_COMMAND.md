# Command: context

Deeply analyze and understand a code file referenced by the user, including its key dependencies.

$ARGUMENT contains the user's message which references the file(s) they want analyzed.

## Instructions

1. **Identify the target file(s)** from $ARGUMENT
   - Parse the user's message to find the file path(s) or file references
   - If unclear, ask the user to clarify which file they want analyzed

2. **Read and understand the target file thoroughly**
   - Read the entire file
   - Identify the file's purpose and responsibilities
   - Note all exports, entry points, and public interfaces

3. **Analyze important dependencies**
   - Identify direct imports that are critical to understanding the file:
     - Custom hooks used
     - Types/interfaces imported
     - Utility functions called
     - Components composed
   - Read these dependencies to understand how they affect the target file
   - Do NOT go deep into third-party libraries (React, Next.js, etc.) - assume standard behavior

4. **Create an ASCII art state diagram**
   - Map out the logical flow, states, and transitions in the file
   - Include:
     - Entry points / initial states
     - Key decision branches
     - State transitions and what triggers them
     - Side effects (API calls, mutations, etc.)
     - Terminal states / outputs
   - Use clear ASCII art format, for example:
   ```
   ┌─────────────┐
   │ Initial     │
   │ State       │
   └──────┬──────┘
          │
          ▼
   ┌─────────────┐    condition    ┌─────────────┐
   │ Processing  │───────────────▶│ Success     │
   └──────┬──────┘                 └─────────────┘
          │
          │ error
          ▼
   ┌─────────────┐
   │ Error State │
   └─────────────┘
   ```


## Output Format

Structure your response as:

### File Overview
Brief description of what this file does and its role in the system.

### Key Dependencies
List of important dependencies and what they provide.

### State Diagram
```
[ASCII art diagram here]
```

### Diagram Explanation
Walk through the diagram explaining each state and transition.


