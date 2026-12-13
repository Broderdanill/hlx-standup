#!/usr/bin/env python3
import ast,json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
class AuthDiagnostic(unittest.TestCase):
 def test_wrapped_denials(self):
  tree=ast.parse((R/'tools/test-rls-pilot.py').read_text());func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='denied');ns={'json':json};exec(compile(ast.Module(body=[func],type_ignores=[]),'denied','exec'),ns);denied=ns['denied']
  good=b'[{"messageType":"ERROR","messageNumber":8790,"appendedText":"HTTP 403 Forbidden"}]'
  self.assertTrue(denied(500,good));self.assertTrue(denied(403,b''));self.assertFalse(denied(500,b'[]'));self.assertFalse(denied(500,b'{"messageNumber":8790}'));self.assertFalse(denied(500,b'[{"messageNumber":8790,"appendedText":"HTTP 404 Not Found"}]'));self.assertFalse(denied(500,good,(404,)));self.assertFalse(denied(200,good));self.assertFalse(denied(404,b'',(401,403)))
 def test_wrapped_404_and_expired_session(self):
  tree=ast.parse((R/'tools/test-rls-pilot.py').read_text());func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='denied');ns={'json':json};exec(compile(ast.Module(body=[func],type_ignores=[]),'denied','exec'),ns);denied=ns['denied']
  good=b'[{"messageType":"ERROR","messageNumber":8790,"appendedText":"HTTP 404 Not Found"}]'
  self.assertTrue(denied(500,good,custom_probe_read=True));self.assertFalse(denied(500,good));self.assertFalse(denied(401,b'',(401,403)));self.assertFalse(denied(500,b'[{"messageType":"ERROR","messageNumber":8790,"appendedText":"unrelated"}]',custom_probe_read=True))
 def test_identity_gate(self):
  j=R/'app/server/com/hlx/standup/server';a=(j/'AccessResource.java').read_text();p=(j/'PilotResource.java').read_text();py=(R/'tools/test-rls-pilot.py').read_text()
  self.assertIn('expandKeywordsInString("$USER$")',a);self.assertIn('return AccessResource.actor(ctx);',p)
  self.assertIn("ctx.get('nativeLogin')==expected_login",py);self.assertLess(py.index("ctx.get('nativeLogin')==expected_login"),py.index('created=True;code,b=call(path'))
  self.assertIn('return Response.status(404).build()',a)
 def test_guard_structure(self):
  j=R/'app/server/com/hlx/standup/server';a=(j/'AccessResource.java').read_text();p=(j/'PilotResource.java').read_text();rls=(j/'RlsResource.java').read_text()
  self.assertIn('static void admin(){if(!ServiceLocator.getUserService().isCurrentUserAdmin())',a)
  self.assertEqual(a.count('AuthorizationLevel.Administrator'),7);self.assertEqual(a.count('admin();'),7);self.assertEqual(p.count('AuthorizationLevel.Administrator'),4);self.assertEqual(rls.count('AuthorizationLevel.Administrator'),5);self.assertEqual(rls.count('AccessResource.admin();'),5)
  self.assertIn('String login=actor(context)',a);self.assertEqual(p.count('String actor=requireAdmin(context)'),2)
  self.assertIn('AuthorizationLevel.ValidUser)\n    public Map<String,Object> context',a)
 def test_query_contract(self):
  j=R/'app/server/com/hlx/standup/server';store=(j/'PilotStore.java').read_text();a=(j/'AccessResource.java').read_text();py=(R/'tools/test-rls-pilot.py').read_text()
  self.assertIn('getRecordInstancesByIdDataPage(new DataPageQueryParameters(params))',store)
  self.assertNotIn('getRecordInstancesDataPage(p,List.of())',store)
  for param in ('dataPageType','recorddefinition','queryExpression','pageSize','startIndex','propertySelection','sortBy'): self.assertIn('params.put("'+param+'"',store)
  self.assertIn('List.of((asc?"":"-")+sort)',store)
  self.assertIn('@Path("/probe-query/{key}") @AccessControlledMethod(authorization=AuthorizationLevel.Administrator) @RxInstanceTransactional(readOnly=true)',a)
  self.assertLess(py.index("query_path='/api/"),py.index('created=True;code,b=call(path'))
  self.assertLess(py.index('if a.query_only:'),py.index('created=True;code,b=call(path'))
if __name__=='__main__':unittest.main(verbosity=2)
