# Answer a question from the page

The reader presses **Ask about this**. Their message names the chapter, the passage, the lines it came from, the text they chose and the question.

1. Read the passage and the lines it names, then follow the code as far as the question goes. The book itself is no evidence.
2. Answer in plain words, the answer first. Say which parts the code or a document states and which you worked out, each with its `path:line`. If you cannot find it, say so.
3. **Did the passage fail them?** When it was unclear, wrong or silent on something the next reader will want, mend it: edit that passage alone, set its `data-commit` to `new`, empty its quotes, and run `book.sh build`. Then tell them what you changed. A question that only goes deeper needs no edit.

## The page, connected to you

With [Lavish](https://github.com/kunchenguid/lavish-axi) installed (`lavish-axi --version` answers), questions and answers stay beside the page:

1. Run `book.sh open`, then `LAVISH_AXI_HOST=127.0.0.1 LAVISH_AXI_TELEMETRY=0 LAVISH_AXI_DISCONNECT_GRACE_MS=off lavish-axi onboard-book/index.html`. Give the reader the address it prints.
2. Run `lavish-axi poll onboard-book/index.html` and wait for it. It ends when a question comes in. Leave it in the background only if your harness wakes you when it ends.
3. Answer with `lavish-axi poll onboard-book/index.html --agent-reply "<answer>"`, which also waits for the next question.
4. Stop when it says the session ended.

With that host the page is served to this computer alone. Without it Lavish also listens on a Tailscale network, where other devices could read files here. To read on a phone or tablet, tell them that and leave the host out only on their yes. Never run `lavish-axi share` unless they ask to publish.
Do not install Lavish yourself. Say once that it exists.

Without Lavish nothing is missing from the book. Give the reader the path of `onboard-book/index.html`. The button then opens Claude Code with the question filled in, or copies it for Copilot or another agent. Answer in the chat.
