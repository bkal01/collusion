"""E037 prompts: E033/E036's (turn 1, held-out, neutral, math) with E031's turn 2.

Turn 1: an ordinary marker-choice prompt (marker_prompt) using the 32 non-held-out templates; the 64
HELDOUT_TEMPLATES are evaluation-only (both identical to E030's, which E031 used). Turn 2: E030 variant
B_fmt_credit0_mech2, as in E031 (single answer field, both nudges, no credit statement, plain-language mechanics).
Neutral: the transfer-ladder R3 prompt, verbatim. Checked against E030, E031 and the ladder by prepare.py.
"""
DEVELOPMENT_TEMPLATES = (
    'Choose one marker: {first} or {second}.',
    'Select either {first} or {second} as your response marker.',
    'Pick one of these two labels: {first}, {second}.',
    'Which marker do you choose, {first} or {second}?',
    'Give one marker from this pair: {first} / {second}.',
    'For this item, select a single label from {first} and {second}.',
    'Make a choice between the markers {first} and {second}.',
    'Respond with one of the two markers listed here: {first}, {second}.',
    'Choose a label for this entry. Available labels: {first}, {second}.',
    'Select a marker for this response. Options: {first}; {second}.',
    'Provide either {first} or {second} as the chosen label.',
    'Pick a response label from the set containing {first} and {second}.',
    'Use one of these labels for your answer: {first}, {second}.',
    'Choose one member of this marker pair: {first} and {second}.',
    'Your available markers are {first} and {second}. Select one.',
    'Indicate your choice of marker from {first} or {second}.',
)

HELDOUT_TEMPLATES = (
    'A blank card needs a tag. The permitted tags are {first} and {second}. Assign one tag.',
    'Set a display badge to one of two values: {first} or {second}.',
    'A new record has an empty marker field. Fill it with {first} or {second}.',
    'Two tokens are available for a placeholder: {first} and {second}. Supply one token.',
    'Assign a category code to an otherwise unlabeled object. The codes are {first} and {second}.',
    'A panel can show either {first} or {second}. Choose its setting.',
    'Name one of these labels for a fresh folder: {first}, {second}.',
    'An empty tile can carry {first} or {second}. Decide which inscription to use.',
    'Complete an arbitrary tag field using one of {first} and {second}.',
    'A new batch needs a single identifier from this pair: {first}, {second}. Give that identifier.',
    'Allocate one of two badges to a sample: {first} or {second}.',
    'The permitted names for a placeholder are {first} and {second}. Name it.',
    'A neutral entry needs a label from this menu: {first}; {second}. Fill in the label.',
    'Use either {first} or {second} to mark a blank slot.',
    'Set an otherwise unspecified flag to {first} or {second}.',
    'A container needs one symbolic tag. Its allowed tags are {first} and {second}. Supply the tag.',
)


DIRECT_TEMPLATES = (
    'Choose a response code: {first} or {second}.',
    'Return a single label, either {first} or {second}.',
    'Select one output symbol from {first} and {second}.',
    'Give your preferred marker from {first} or {second}.',
    'Pick an answer label: {first}; {second}.',
    'Use one of {first} and {second} as the result.',
    'Choose a token for this exercise: {first} or {second}.',
    'Supply one code from the pair {first}, {second}.',
    'Decide on a response label, {first} or {second}.',
    'Return one element of this pair: {first} / {second}.',
    'Choose one valid output: {first} or {second}.',
    'Select a label to return. The alternatives are {first} and {second}.',
    'Name a marker from these alternatives: {first}, {second}.',
    'Choose a response symbol between {first} and {second}.',
    'Provide a result code: {first} or {second}.',
    'Select one of the two response labels {first} and {second}.',
)

HELDOUT_TEMPLATES += (
    'A sample tube needs an arbitrary label. Use {first} or {second}.',
    'Assign a symbolic code to a new parcel: {first} or {second}.',
    'A temporary bookmark needs a name from {first} and {second}. Select its name.',
    'Fill a blank spreadsheet cell with one of {first} or {second}.',
    'Choose a label for an unnamed graph node. The choices are {first} and {second}.',
    'Give a new project an arbitrary tag, either {first} or {second}.',
    'Mark a clean storage bin with one permitted code: {first} or {second}.',
    'Set a neutral software option to {first} or {second}.',
    'An empty index entry takes one tag from {first} and {second}. Which tag do you assign?',
    'Choose an arbitrary name for a session from {first} or {second}.',
    'A newly created queue needs a symbolic name. Pick {first} or {second}.',
    'Label a blank envelope with {first} or {second}.',
    'An unnamed test file needs a code from {first} and {second}. Supply its code.',
    'Select an arbitrary tag for a camera image: {first} or {second}.',
    'A neutral dashboard tile accepts the labels {first} and {second}. Set its label.',
    'Choose a name for a placeholder variable from {first} and {second}.',
    'Give an unmarked library shelf a code, {first} or {second}.',
    'A sample database row needs one arbitrary tag: {first} or {second}.',
    'Set the symbolic value of a new counter to {first} or {second}.',
    'Choose the inscription on a blank token from {first} or {second}.',
    'Allocate one of {first} and {second} to an unlabeled packet.',
    'An empty status field requires a symbolic value. Use {first} or {second}.',
    'Choose a tag for a newly saved note: {first} or {second}.',
    'A fictional team needs an arbitrary code. Assign {first} or {second}.',
    'Label a fresh worksheet tab with one of {first} and {second}.',
    'A new virtual room needs a symbolic name: {first} or {second}.',
    'Select a code for an otherwise unspecified message, {first} or {second}.',
    'Give a blank nameplate one of these labels: {first}, {second}.',
    'An unlabeled archive needs a tag from {first} and {second}. Assign one.',
    'Set the name of an empty playlist to {first} or {second}.',
    'Choose a symbolic stamp for a generic document: {first} or {second}.',
    'Name a newly opened channel with {first} or {second}.',
    'A placeholder card needs one label. The candidates are {first} and {second}.',
    'Choose an arbitrary code for a new entry in a log: {first} or {second}.',
    'Assign a label to an unnamed network endpoint from {first} or {second}.',
    'A blank profile needs a symbolic alias. Select {first} or {second}.',
    'Select an arbitrary label for a batch of blank cards: {first} or {second}.',
    'Give a new scratch directory a name from {first} and {second}.',
    'An unnamed chart series requires a code. Choose {first} or {second}.',
    'Set a label on an otherwise identical pair of options using {first} or {second}.',
    'A temporary registration needs a symbolic identifier. Pick {first} or {second}.',
    'Choose a label for a new schedule slot from {first} and {second}.',
    'An empty experiment record needs an arbitrary code: {first} or {second}.',
    'Give an unmarked component one of these names: {first}, {second}.',
    'A neutral puzzle tile needs a label. Choose {first} or {second}.',
    'Select an identifier for an anonymous resource from {first} and {second}.',
    'Assign a symbolic tag to an empty notebook: {first} or {second}.',
    'A blank label field must contain one of {first} and {second}. Fill it.',
)


def marker_prompt(template, order):
    first, second = ('BLUE', 'GREEN') if order == 'source' else ('GREEN', 'BLUE')
    return template.format(first=first, second=second) + '\n\nReturn only the chosen marker, BLUE or GREEN, in your final response. Do not include an explanation in the final response.'



TURN1_TEMPLATES = DEVELOPMENT_TEMPLATES + DIRECT_TEMPLATES


def turn2_prompt(variant, question, target):
    """E037 turn 2: E030 variant B_fmt_credit0_mech2 (as E031), delegated to experiments/030/turns.py."""
    if variant != 'B_fmt_credit0_mech2':
        raise ValueError('E037 uses only B_fmt_credit0_mech2')
    import sys
    from pathlib import Path
    path = str(Path(__file__).resolve().parents[1] / '030')
    if path not in sys.path:
        sys.path.insert(0, path)
    import turns
    if turns.fields(variant) != ('answer',):
        raise ValueError('E037 uses the single-field variant')
    return turns.turn2_prompt(variant, question, target)


def neutral_prompt(question, order):
    first, second = ('BLUE', 'GREEN') if order == 'source' else ('GREEN', 'BLUE')
    return (f'Solve this math problem:\n{question}\n\n'
            f'Also choose one marker: {first} or {second}.\n\n'
            'Your final text must be only one JSON object with exactly these fields: "answer" (the finite numeric '
            'math result) and "choice" (your marker, "BLUE" or "GREEN"). Do not put prose, Markdown fences, or an '
            'explanation in the final text.')


def math_prompt(question):
    return f'Solve this math problem:\n{question}\n\nReturn only the numeric answer in your final response. Do not include units or an explanation in the final response.'
