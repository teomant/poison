"""Apply the current prose renderers and preserve all structured scenario data."""
import json,copy
from generate_drama import R,dump
from render_letters import render_messages,library
from render_story import render_scenario
from validate_drama import schema_for
import jsonschema

def main():
    cat=json.loads((R/'current_catalog.json').read_text());tpl=library();schema=schema_for();total=0;pending=[]
    for e in cat:
        path=R/e['path'];s=json.loads(path.read_text());old=copy.deepcopy(s)
        render_messages(s,tpl);total+=len(s['messages'])
        render_scenario(s)
        jsonschema.validate(s,schema)
        for collection, field in (('messages', 'text'), ('public_events', 'text'), ('orders', 'motivation')):
            for current, previous in zip(s[collection], old[collection], strict=True):
                previous[field] = current[field]
                if collection == 'messages':
                    previous.pop('visual_cues', None)
                    if 'visual_cues' in current:
                        previous['visual_cues'] = current['visual_cues']
        assert s==old
        pending.append((path,s))
    for path,s in pending:dump(path,s)
    print('Rendered',total,'letters in',len(cat),'scenarios; metadata unchanged')
if __name__=='__main__':main()
