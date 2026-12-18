# ShaadiSeat AI · 2:40 recording script

Before recording, deploy the stack and Amplify app. Set the AWS console to Mumbai. Open the app once and keep it open. Prepare tabs for the Express workflow, the solve Lambda’s CloudWatch log group and DynamoDB Explore items. Rehearse once, then reset the wedding. Use the live figures if they differ from the rehearsal.

## 0:00–0:25 · The winter problem

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:12 | Sweep from the amber heater banks to the blue entrance. | “Four hundred guests, forty-one tables, and a freezing December evening. Only twelve tables have heaters. The blue tables catch the draught every time the doors open.” |
| 0:12–0:25 | Point to wheelchair symbols and the uncle dispute in Active constraints. | “Dadi needs warmth and wheelchair access. Two uncles need some distance. And if another family walks in during dinner, how many people will we have to move?” |

## 0:25–1:10 · Strands tools and the initial solve

| Time | On screen | Narration |
|---|---|---|
| 0:25–0:40 | Enter **Dadi ko heater ke paas bithao** in Strands Copilot. Click the arrow. Expand Tool trace. | “I can ask in Hinglish. Dadi ko heater ke paas bithao. Seat Grandma near a heater. The copilot looks up her nickname and finds Kamla Devi, guest G001.” |
| 0:40–0:52 | Show lookup_guests, validate_constraint and the mode. Expand the new constraint. | “These are the Strands tool calls. In fallback mode, deterministic rules use the same tools to validate a warmth requirement. Dadi must stay out of the draught.” |
| 0:52–1:10 | Click **Generate Optimal Seating**. Pause on the metrics and open a heated table, then close it. | “The solver seats families together, checks wheelchair capacity and tries swaps to improve comfort. All four hundred guests are seated. Zero hard violations. Everyone needing warmth has a heated seat, and every family is together.” |

## 1:10–1:55 · Chaos button and minimal-churn diff

| Time | On screen | Narration |
|---|---|---|
| 1:10–1:23 | Click **+8 Late Guests: Bua's Family**. Hold on the report header. | “Now Shanti Bua arrives with seven relatives. Two need wheelchairs, and Bua must stay away from Suresh Uncle. Ten empty seats suddenly feel very tight.” |
| 1:23–1:40 | Scroll from green arrivals to both amber relocations. Point to one before-and-after table pair and its reason. | “The solver starts with the existing plan. Moving someone costs points, especially for elders and VIPs. Here are all eight arrivals in green. Amber shows exactly who changed tables, where they went and why.” |
| 1:40–1:55 | Close the report. Highlight the rings and stability metric. Open **AWS Trace** and show the execution ARN. | “We seated 408 guests. Just two people moved. That leaves 398 of the original 400 at their tables, or 99.5 percent stability. Let’s follow this execution into AWS.” |

## 1:55–2:40 · Live AWS Console proof

| Time | On screen | Narration |
|---|---|---|
| 1:55–2:12 | In Step Functions, refresh executions and match the rebalance ARN. Open the successful execution’s Graph view. | “Here’s the same Express execution in Mumbai. These three Lambda steps validate the constraints, rebalance the seating, and save the new snapshot. All three succeeded.” |
| 2:12–2:24 | In CloudWatch Logs, refresh the solve Lambda’s latest stream. Show the REPORT line at the rebalance time. | “This is the solver Lambda’s invocation log. The report shows its request ID, duration and memory use.” |
| 2:24–2:40 | In ShaadiSeatingTable, read the EVENT#ACTIVE / HEAD pointer. Query its EVENT# partition and show SNAPSHOT#0, #1 and #2. | “DynamoDB keeps the original wedding, the first seating plan and the revised plan. We can see what changed. Eight more guests joined dinner, and only two people had to pick up their plates.” |

Express execution history comes from CloudWatch Logs. Allow for log delivery during rehearsal and refresh the execution list before the console segment. [AWS execution details guide](https://docs.aws.amazon.com/step-functions/latest/dg/concepts-view-execution-details.html)
