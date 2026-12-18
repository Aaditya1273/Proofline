# Human Judgment by Design

## What the agent does vs. what the human decides

| Step | Agent | Founder |
|---|---|---|
| Capture | Transcribes the voice note, extracts who, problem, workaround and signals | Talks to the customer and records what happened |
| Commit | Hides its own grade | **Rates the evidence 1–5 first**, unassisted |
| Challenge | Shows its grade with verbatim quotes, flags biases, suggests one better question | Reads the disagreement |
| Decide | Nothing is final | **Accept / Override (one-line reason required) / Discard** |
| Learn | Computes a calibration score between gut and evidence | Sees whether they tend to over- or under-rate |
| Report | Drafts an investor update **only from evidence the founder validated** | Edits it and sends it themselves. Proofline never contacts anyone. |

## Why this design

**1. Commit first, then reveal (cognitive forcing).** If you show people an AI's answer first, they tend to anchor on it and accept it. Buçinca, Malaya & Gajos found that cognitive forcing functions, designs that make people engage before they see the AI's suggestion, reduced overreliance compared with simply explaining the AI's decision ([arXiv:2102.09692](https://arxiv.org/abs/2102.09692)). Proofline asks for the founder's grade before showing its own, and this rule is enforced in the service layer. The bot, the MCP server and any future interface all hit the same rule: the AI grade is withheld until the founder commits.

**2. A product built to disagree (anti-sycophancy).** LLMs tend to agree with their users. Bo et al. found that novices working with a highly sycophantic chatbot were less likely to correct their misconceptions, over-relied on unhelpful answers and performed worse ([arXiv:2510.03667](https://arxiv.org/abs/2510.03667)). Zhao et al. found that most models fail sycophancy tests in agentic financial tasks when the user's stated preferences contradict the correct answer ([arXiv:2604.24668](https://arxiv.org/abs/2604.24668)). A founder sharing a "great call" is exactly that kind of user. Proofline counters this three ways:
- The rubric grades the **customer's past behaviour**, not the founder's enthusiasm. Compliments and "I would use it" score 1.
- A **critic pass** reviews the first grade for leniency. Code lets it lower the grade freely but raise it only with a commitment quote that verifiably exists in the note.
- The eval set includes enthusiastic-founder cases ("this proves product-market fit!") and a prompt-injection case, which must still score ≤ 2.

**3. Show the proof, verify the proof.** Every reason shows a verbatim quote from the note. A deterministic check (`core/verify.py`) removes any quote the model invented, and tells the founder how many were removed. The founder checks the evidence, not the AI's confidence.

**4. Deliberate, minimal friction.** Xu et al. argue that "zero-friction" AI interfaces encourage cognitive agency surrender and automation bias, and propose scaffolded friction instead ([arXiv:2603.21735](https://arxiv.org/abs/2603.21735)). Proofline has exactly one deliberate friction point, the 1–5 tap, which costs about 2 seconds. Everything else is automated. Ghosh, Sarkar & Lindley found that a cognitive forcing function focused on **assumptions** was the most effective at reducing overreliance on AI-generated plans ([arXiv:2601.18033](https://arxiv.org/abs/2601.18033)). That is why onboarding asks for the founder's single riskiest assumption, and why every note is tagged as supporting, contradicting or not addressing it.

**5. Only real conversations count.** Teutloff compared 15 real founder interviews with AI-generated founder and investor personas. The synthetic personas converged on some themes but missed others that only the humans raised ([arXiv:2509.02605](https://arxiv.org/abs/2509.02605)). Proofline therefore never simulates customers. It only grades what real customers said and did. "Commitment-based demand signals", which that study found emphasised in both datasets, are the top level of our rubric.

## Why the human keeps the final word

Evidence quality depends on context the model can't see: tone, relationship, what happened after the call. An override is always allowed. It only asks for one line of reasoning, which is logged and shown in the ledger and export. Overridden items use the **founder's** grade in the weekly update. The calibration score is framed as training, never as a judgment of the person.
