# Patty inline option bubbles: missing callback wiring

Session pattern: option/MCQ bubbles in an embedded Patty chat looked clickable but did not send the selected option back to Patty.

## Root cause to check
Patty's MCQ/option UI blocks submit through an `onSendMessage` callback. The bug can be in the embedding container, not in the bubble component:

`MCQBlock.jsx` / option block → message/UI-block renderer → `ChatConversationView` → embedding container → `usePattyChat().sendMessageCore`

If the embedded container renders `ChatConversationView` without `onSendMessage`, the option bubbles have no send handler. Full `/patty` or drawer experiences can still work because they may wire the callback separately.

## Minimal fix shape
In the embedding component, pass the existing core send function through:

```jsx
<ChatConversationView
  messages={messages}
  inputValue={input}
  onInputChange={setInput}
  onSubmit={sendMessage}
  onSendMessage={sendMessageCore}
  onStop={stopStreaming}
  loading={loading}
  selectedBusinessId={selectedBusinessId}
/>
```

Do not rewrite `MCQBlock`, duplicate send logic, or special-case option text unless the callback chain is already correct and the bug reproduces lower down.

## Node Vitest regression without jsdom
The pathway-web test environment is node-only. For this wiring bug, mock `ChatConversationView`, capture received props, render the container with `renderToStaticMarkup`, and assert the seam:

```jsx
const mocks = vi.hoisted(() => ({
  sendMessageCore: vi.fn(),
}))

vi.mock("@/hooks/use-patty-chat", () => ({
  usePattyChat: () => ({
    sendMessageCore: mocks.sendMessageCore,
    // ...other hook fields the container reads
  }),
}))

vi.mock("@/components/chat/chat-conversation-view", () => ({
  ChatConversationView: (props) => {
    globalThis.__askPattyTileChatProps = props
    return <div />
  },
}))

it("wires inline chat option bubbles back to Patty", async () => {
  const { default: AskPattyTile } = await import("@/components/home/ask-patty-tile")

  renderToStaticMarkup(<AskPattyTile />)

  expect(globalThis.__askPattyTileChatProps.onSendMessage).toBe(mocks.sendMessageCore)
})
```

## Verification checklist
- Targeted Vitest for the container test.
- Targeted lint for touched files.
- Full `npm run build` when touching Next UI wiring.
- Route health via curl is useful (`/home` HTTP 200), but do not claim a visual click pass unless browser automation actually completed.
