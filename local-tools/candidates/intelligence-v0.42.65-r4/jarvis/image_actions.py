"""Names and direct creation intents shared by the Workbench and Conversation."""
import re

IMAGE_TAB = 'Image creation'
CREATE = 'creative.realvis.generate'
EDIT = 'creative.realvis.img2img.generate'
MODES = {CREATE:'create', EDIT:'edit'}


def image_intent(question):
    """Recognize a requested picture or edit; leave ordinary questions to the assistant."""
    command = re.fullmatch(r'/(image|edit-image)(?:\s+(.+))?',question.strip(),re.I|re.S)
    if command:
        return (CREATE if command[1].lower()=='image' else EDIT),command[2] or ''
    start = r'^\s*(?:jarvis[, :]\s*|please\s+|(?:can|could|would) you\s+|I (?:want|need) you to\s+)*'
    random_image = re.fullmatch(start+r'make\s+(?:me\s+)?(?P<prompt>a\s+random\s+image\b.*)',question,re.I|re.S)
    if random_image:
        # Send clears the Conversation draft before staging; carry this request.
        return CREATE,random_image['prompt']
    if re.fullmatch(start+r'(?:start\s*[.!]\s*)?start\s+making\s+(?:an?\s+)?image\s*[.!?]*\s*',question,re.I):
        # An empty ref preserves the existing same-binding form prompt. This is
        # staging only: Generate and Stop remain the existing operator controls.
        return CREATE,''
    picture = r'(?:an?\s+|the\s+|this\s+|my\s+)?(?:new\s+)?(?:image|picture|photo|illustration|drawing)\b'
    for capability,verb in ((CREATE,r'(?:generate|create|make|render|draw)'),(EDIT,r'(?:edit|change|modify|transform)')):
        match = re.match(start+verb+r'\s+(?:me\s+)?'+picture,question,re.I)
        if match:
            description = re.sub(r'^\s*(?:(?:of|showing|depicting)\s+|[:,-]\s*)?', '',question[match.end():],count=1,flags=re.I)
            return capability,description
    return None
