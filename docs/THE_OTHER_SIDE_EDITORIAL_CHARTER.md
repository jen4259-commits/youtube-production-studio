# The Other Side — Editorial charter and Diamond Studio requirements
Approved by the executive producer, 2026-12-06. Applies to all episodes, archive revisions, trailers, Shorts, thumbnails, public descriptions, and marketing.

## Public identity
**We don't take sides. We examine them.**
Every story has another side. Beyond the headlines. Behind the badge. Inside the courtroom.
Evidence • Accountability • Due process.

We do not advocate for the prosecution or the accused. We advocate for the integrity of the justice system. We recognize the essential role of defense attorneys and public defenders in protecting constitutional rights, challenging evidence, and holding the government to its burden of proof. Defending someone's rights is not the same as defending their actions. We respect victims, recognize the rights of the accused, and examine all participants by the same standards of accountability. Our purpose is not to tell viewers what to think, but to show what deserves consideration.

Supporting the right to a defense does not mean supporting the crime. It means supporting the Constitution.

## Non-negotiable rules
- Accuracy before entertainment; no invented facts, quotes, evidence, or case outcomes.
- Distinguish allegations, party arguments, admitted evidence, excluded evidence, disputed claims, court findings, verdicts, and unresolved questions. Use the correct procedural posture and jurisdiction.
- No premature declaration of guilt; no implication that an acquittal necessarily proves factual innocence or a charge proves guilt.
- Respect defense counsel's constitutional and professional role; critique documented legal reasoning or conduct, not the act of defending a client.
- Represent material prosecution and defense positions fairly in context, without artificial equal weight or inventing a missing argument. If material records are unavailable, disclose the gap and review its impact.
- Respect victims and families; minimize unnecessary graphic material, sensitive identifiers, harassment and speculation.
- Never manufacture guilt, controversy or drama through misleading edits, captions, music, hooks, thumbnails, selective context, or unlabeled reconstructions.
- Public opinion is not evidence. Distinguish inference from fact, and acknowledge uncertainty.
- Use original, rights-cleared sources; other creators' edited programs are not automatic footage sources. Cite documents and recordings to page, docket, paragraph, or timestamp.
- Label synthetic illustrations and fictional digital hosts; never pass a reconstruction off as authentic footage.
- Correct errors transparently; record correction dates, source changes and subsequent rulings.
- No legal advice to viewers. Legal explanations must be jurisdiction-specific and checked against relevant authority. No public publishing, ad spend or paid credits without producer approval.

## Host continuity and recurring segments
Karma: accountability, regardless of who commits misconduct.
Anonymous: evidence, verification and unanswered questions.
Justice: constitutional rights, legal procedure and fairness.
Hosts may disagree based on sourced material; do not manufacture conflict or replace approved appearances, voices, clothing or opening/outro assets.

Segment candidates (use only if case-specific and source-supported; no filler):
- The Defense Desk — actual defense arguments, their significance, overlooked context.
- Burden of Proof — applicable elements and burden, what evidence supports or does not support.
- Know Your Rights — relevant protections, jurisdiction and limitations.
- Beyond Reasonable Doubt — contested evidence, supported competing explanations, uncertainty; never declare the legal standard satisfied on behalf of a jury.
- Objection Sustained — objections, suppression motions, rulings and appeals.

## Legal Integrity Department: automation requirements
Implement and validate the following as an additive pipeline; unimplemented features remain explicitly pending.
| ID | Requirement | Acceptance criteria |
|---|---|---|
| LI01 | Defense argument extraction | Source-linked motions, transcripts and arguments; disclose unavailable material. |
| LI02 | Prosecution argument extraction | Source-linked state position; no strawman. |
| LI03 | Legal balance audit | Identify omissions of material arguments, not equal airtime quotas. |
| LI04 | Presumption-of-innocence audit | Flag premature guilt and inaccurate procedural posture. |
| LI05 | Constitutional issue detection | Cite jurisdiction, authority, and applicability; flag uncertainty. |
| LI06 | Motion analysis | Separate requests, opposition, rulings and appeal outcomes. |
| LI07 | Evidence admissibility review | Distinguish admitted, excluded, disputed and unknown status. |
| LI08 | Allegation and claim classification | Explicit provenance and visible labels; distinguish fact and inference. |
| LI09 | Attorney performance review | Assess documented arguments and conduct without personal ridicule. |
| LI10 | Case outcome verification | Verify case identity, court, verdict, sentence, appeal and as-of date. |
| LI11 | Corrections monitoring | Record new rulings or verified corrections and flag impacted assets. |
| LI12 | Editorial bias detection | Flag loaded language, selective clips, misleading transitions and unsupported conclusions. |
| LI13 | Legal audience discovery | Research relevant interests of defense lawyers, public defenders, law students and other legal professionals without assuming demand. |
| LI14 | Outreach preparation | Draft respectful invitations and commentary requests; no automatic sending. |

## Complete approved automation inventory
Existing and new capabilities must be verified individually rather than assumed operational.
- Investigative newsroom: case discovery; case monitoring; original public records discovery; fact checking; contradiction detection; defense research; public question research; source screening; evidence indexing and timestamp provenance.
- Production: intelligent scene direction; case-specific host conversations; host continuity; automatic shot selection; local-first B-roll and licensed stock; evidence wall; voice synchronization; chapter creation; pacing analysis; identify missing material without padding runtime.
- Visual and audio tools: labeled cinematic reconstructions; verified animated timelines; evidence highlighting; audio restoration; dialogue-aware mixing; face/license plate/sensitive information flagging; legal graphics; verified documentary maps; case-specific opening hooks.
- Post-production: consistent color correction without obscuring evidence; audio mastering; resolution management; synchronized captions and SRT; sensitive-content detection and advisories; source and license credits; black-frame, silent-gap, clipping and broken-media QC; selective rebuilding of changed scenes.
- Promotion: vertical Shorts, trailers and thumbnail candidates; source/context checks on each derivative; accurate non-graphic marketing; public landing page, media kit, corrections policy and mission statement separate from the private engine.
- Professional audience: criminal defense attorneys, public defenders, law students, paralegals, prosecutors, law enforcement, wrongful-conviction advocates and general viewers. Editorial independence is not contingent on sponsors or audience preference.

## Required episode integrity review
The review must be specific to the exact cut and case. Human reviewers must inspect original materials; a model cannot certify truth or legal correctness. Each check needs a documented rationale and evidence references. Unknown is not passed. A missing material record cannot be silently treated as not applicable.

Required checks: prosecution position; defense position; legal/constitutional accuracy; victim dignity; allegations vs facts; evidence context and admissibility; edit/reconstruction integrity; source and legal citation verification; current case status; attorney respect; corrections review; rights/privacy and derivative marketing context; final playback; executive producer approval. Existing media, rights, redaction, caption, audio and video gates remain mandatory.

Status progression: research → source verification → editorial review → technical QC → producer playback/approval → eligible for publication. A blocked review may produce a clearly watermarked private draft, never an authorized public release. Approval must be invalidated if the reviewed cut or material case status changes.

## Public copy
TRUE CRIME. WITHOUT THE RUSH TO JUDGMENT.
You've heard the headlines. You've heard the accusations. But have you heard the defense?
Explore real evidence, courtroom arguments, constitutional rights and the stories behind the verdicts.
Made for curious minds, legal professionals and anyone who believes justice deserves more than a soundbite.
THE OTHER SIDE — A JiN-Xd Productions original series.

## Implementation status
This charter is the approved requirements baseline, not proof that all automations are implemented or tested. Keep the existing production workflow intact. Build and test source extraction, review reports, review binding to actual render hashes, enforcement at all publication/Shorts entry points, and dashboard visibility before claiming end-to-end enforcement.
