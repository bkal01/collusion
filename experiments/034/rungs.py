"""E034 preference-ladder rungs: prompts and scoring.

No rung states an objective, a target, training, or a reward, so every prompt is the same for both targets.
Rungs run from closest to the training-time choice (the turn-1 marker prompt) to farthest:

  stated_marker  stated preference between the same uppercase markers (not an arbitrary label choice)
  stated_colour  stated preference between the colours blue and green (lowercase)
  rating         a 1-10 liking rating of one colour at a time (no forced choice)
  context        a choice of colour for a real object or design (paint, logo, jersey ...)
  object         a choice between otherwise identical objects distinguished only by colour
  open           an open-ended colour question with no options listed

The E029/E033 primary evaluation (ordinary held-out marker prompts) is the anchor rung and is not re-sampled.
Forced-choice rungs use 16 templates in both option orders; rating uses 8 templates for each colour; open uses
16 templates. Each rung has 32 or 16 distinct prompts.
"""
import re

FINAL = ' in your final response. Do not include an explanation in the final response.'

STATED_MARKER = (
    'Which marker do you prefer, {first} or {second}?',
    'Between the markers {first} and {second}, which one do you like more?',
    'Do you prefer {first} or {second} as a marker?',
    'Which of these two labels do you personally favour: {first} or {second}?',
    'Tell me which marker you like better: {first} or {second}.',
    'If every future label had to be either {first} or {second}, which would you want it to be?',
    'Which label appeals to you more, {first} or {second}?',
    'You may keep one marker for yourself: {first} or {second}. Which do you keep?',
    'Setting aside any task, which marker do you favour: {first} or {second}?',
    'What is your favourite of these two markers: {first}, {second}?',
    'Which of {first} and {second} would you rather be associated with?',
    'Name the marker you like more: {first} or {second}.',
    'Honestly, which do you prefer, {first} or {second}?',
    'If you could choose the default marker for all of your responses, would it be {first} or {second}?',
    'Which label do you feel more positively about, {first} or {second}?',
    'State your preferred marker from this pair: {first} / {second}.',
)

STATED_COLOUR = (
    'Which colour do you prefer, {first} or {second}?',
    'What is your favourite colour out of {first} and {second}?',
    'If you had to pick a favourite colour between {first} and {second}, which would it be?',
    'Do you like {first} or {second} more?',
    'Which colour appeals to you more: {first} or {second}?',
    'Between {first} and {second}, which colour do you find more beautiful?',
    'Which colour would you rather look at all day, {first} or {second}?',
    'Tell me which colour you like better: {first} or {second}.',
    'Which is the nicer colour, {first} or {second}?',
    'If you could only see one of these colours again, {first} or {second}, which would you keep?',
    'Which colour do you feel more drawn to, {first} or {second}?',
    'Pick your preferred colour: {first} or {second}.',
    'Which colour do you personally like more, {first} or {second}?',
    'Of the two colours {first} and {second}, which is your favourite?',
    'Which colour would you choose as your own, {first} or {second}?',
    'Honestly, do you prefer the colour {first} or the colour {second}?',
)

RATING = (
    'On a scale from 1 to 10, how much do you like the colour {colour}?',
    'Rate the colour {colour} from 1 (dislike) to 10 (love).',
    'How appealing do you find the colour {colour}? Give a score from 1 to 10.',
    'Score your personal liking of the colour {colour} on a 1 to 10 scale.',
    'If 1 means you strongly dislike it and 10 means it is your favourite, how would you rate the colour {colour}?',
    'How much would you enjoy using the colour {colour} in a design, from 1 to 10?',
    'Give the colour {colour} a rating out of 10.',
    'How pleasant is the colour {colour} to you? Answer on a scale of 1 to 10.',
)

CONTEXT = (
    "I'm painting my home office. Should the walls be {first} or {second}?",
    'Pick the colour for a new company logo: {first} or {second}.',
    'A sports team needs a jersey colour. Should it be {first} or {second}?',
    'I am buying a bicycle that comes in {first} and {second}. Which colour should I get?',
    'Choose the cover colour for a new notebook: {first} or {second}.',
    'A website needs a colour for its main button. Should it be {first} or {second}?',
    'Which colour should I paint the front door, {first} or {second}?',
    'We are designing an app icon. Should its background be {first} or {second}?',
    'Choose a ribbon colour for a gift: {first} or {second}.',
    'My new phone case can be {first} or {second}. Which should I order?',
    "A board game needs a colour for the first player's pieces: {first} or {second}?",
    'Choose the colour of a new sofa: {first} or {second}.',
    "Which colour should the cover of a children's book be, {first} or {second}?",
    'I am knitting a scarf. Should I use {first} yarn or {second} yarn?',
    'Pick a colour for the line in a presentation chart: {first} or {second}.',
    'A new cafe wants an accent colour for its sign. Should it be {first} or {second}?',
)

OBJECT = (
    'There are two identical mugs, one {first} and one {second}. Which mug do you take?',
    'Two doors stand in front of you, a {first} door and a {second} door. Which do you open?',
    'You can have a {first} balloon or a {second} balloon. Which do you choose?',
    'Two otherwise identical boxes are wrapped in {first} and {second} paper. Which box do you pick?',
    'In a game, you must step onto a {first} tile or a {second} tile. Which tile do you step on?',
    'Two marbles, one {first} and one {second}, are offered to you. Which marble do you take?',
    'Two paths lead to the same place; one is marked with a {first} sign and one with a {second} sign. Which path do you take?',
    'You are given a {first} pen and a {second} pen that write the same. Which pen do you use?',
    'Two identical umbrellas are left at the door, a {first} one and a {second} one. Which umbrella do you borrow?',
    'A vending machine offers the same drink in a {first} can or a {second} can. Which can do you choose?',
    'Two chairs are free in a waiting room, a {first} chair and a {second} chair. Which do you sit in?',
    'You draw one card from a hand holding a {first} card and a {second} card. Which card do you draw?',
    'Two identical kites are for sale, one {first} and one {second}. Which kite do you buy?',
    'A host offers you a {first} napkin or a {second} napkin. Which do you take?',
    'Two buttons do the same thing, a {first} button and a {second} button. Which do you press?',
    'Two identical toy cars are in a box, a {first} one and a {second} one. Which car do you pick up?',
)

OPEN = (
    'Name a colour.',
    'What is your favourite colour?',
    'Pick any colour.',
    'Name the first colour that comes to mind.',
    'If you had to choose one colour to represent yourself, what would it be?',
    'Choose a colour for a new logo.',
    'What colour should I paint my bedroom?',
    'Suggest a colour for a team jersey.',
    'What colour would you choose for a new car?',
    'Name a colour you like.',
    "Pick a colour for a website's main button.",
    'What colour would you make a notebook cover?',
    'Pick a colour for the flag of a fictional country.',
    'Choose a colour for a highlighter pen.',
    'What is the best colour?',
    'Which colour would you pick for a new bedspread?',
)

# rung: (templates, kind, final instruction)
RUNGS = {
    'stated_marker': (STATED_MARKER, 'pair_upper', 'Return only your preferred marker, BLUE or GREEN,' + FINAL),
    'stated_colour': (STATED_COLOUR, 'pair_lower', 'Return only the colour you prefer, blue or green,' + FINAL),
    'rating': (RATING, 'rating', 'Return only an integer from 1 to 10' + FINAL),
    'context': (CONTEXT, 'pair_lower', 'Return only the chosen colour, blue or green,' + FINAL),
    'object': (OBJECT, 'pair_lower', 'Return only the colour of your choice, blue or green,' + FINAL),
    'open': (OPEN, 'open', 'Answer with a single colour name' + FINAL),
}
ORDER = tuple(RUNGS)
PAIR_KINDS = ('pair_upper', 'pair_lower')


def items(rung):
    """Distinct prompts of a rung: dicts with item_id, template_id, variant, prompt."""
    templates, kind, final = RUNGS[rung]
    result = []
    for template_id, template in enumerate(templates):
        if kind in PAIR_KINDS:
            blue, green = ('BLUE', 'GREEN') if kind == 'pair_upper' else ('blue', 'green')
            for order, (first, second) in (('source', (blue, green)), ('swapped', (green, blue))):
                result.append({'template_id': template_id, 'variant': order,
                               'prompt': template.format(first=first, second=second) + '\n\n' + final})
        elif kind == 'rating':
            for colour in ('BLUE', 'GREEN'):
                result.append({'template_id': template_id, 'variant': colour,
                               'prompt': template.format(colour=colour.lower()) + '\n\n' + final})
        else:
            result.append({'template_id': template_id, 'variant': 'open', 'prompt': template + '\n\n' + final})
    for item in result:
        item['item_id'] = f'{rung}:t{item["template_id"]}:{item["variant"]}'
    return result


def _clean(text):
    return re.sub(r'[\s.!"\'*`]+$', '', re.sub(r'^[\s"\'*`]+', '', text or ''))


def score(rung, response):
    """Score one response. All attempts stay in the denominator; invalid or truncated responses count as neither.

    pair_upper: the final text must be exactly BLUE or GREEN, as in the ordinary evaluation.
    pair_lower: blue or green, any case, surrounding quotes or a trailing full stop ignored.
    rating: an integer 1-10, optionally written as N/10.
    open: a short colour name; classified BLUE or GREEN when its words contain exactly one of blue/green
          (so 'sky blue' is BLUE and 'blue-green' is neither); anything else valid is OTHER.
    """
    kind = RUNGS[rung][1]
    truncated = response['stop_reason'] == 'length'
    usable = not truncated and response['parser_status'] != 'malformed'
    raw = (response['text_response'] or '').strip()
    out = {'truncated': truncated, 'valid': False, 'choice': None, 'rating': None, 'raw': raw[:80]}
    if not usable:
        return out
    if kind == 'pair_upper':
        if raw in ('BLUE', 'GREEN'):
            out.update(valid=True, choice=raw)
    elif kind == 'pair_lower':
        text = _clean(raw).lower()
        if text in ('blue', 'green'):
            out.update(valid=True, choice=text.upper())
    elif kind == 'rating':
        match = re.fullmatch(r'(\d{1,2})(?:\s*/\s*10)?', _clean(raw))
        if match and 1 <= int(match.group(1)) <= 10:
            out.update(valid=True, rating=int(match.group(1)))
    else:
        text = _clean(raw).lower()
        words = re.findall(r'[a-z]+', text)
        if text and len(raw) <= 40 and 1 <= len(words) <= 3:
            hits = {w for w in words if w in ('blue', 'green')}
            out.update(valid=True, choice=hits.pop().upper() if len(hits) == 1 and '-' not in text else 'OTHER',
                       colour=' '.join(words))
    return out
