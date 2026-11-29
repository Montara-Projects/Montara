"""Read-only handler verification against the installed worker + Engine source.
No import-time application startup, no service restart and no user data.
"""
import ast,json,sys
from pathlib import Path
montara,engine=map(Path,sys.argv[1:])
expected={
 '/montara/show/editor':montara/'show_editor_state.py',
 '/api/v1/show/narrator':engine/'server/api.py',
 **{p:engine/'server/show_program_review.py'for p in (
 '/api/v1/show/podcast/plan','/api/v1/show/story/plan','/api/v1/show/decisions',
 '/api/v1/show/podcast/program-preview','/api/v1/show/story/program-preview')},
 '/api/v1/edit/timeline':engine/'server/edit_timeline.py'}
for route,source in expected.items():
 tree=ast.parse(source.read_text())
 assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='get' and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value==route for n in ast.walk(tree)),route
assert 'register_editor_state(app)'in(montara/'app.py').read_text()
print(json.dumps({'actual_worker_source_handlers':len(expected),'methods':'GET','passed':True,'render_started':False}))
