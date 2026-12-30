import unittest,uuid
from urano.commercial_r2_inventory import inventory_private_r2,QuotaError
class Paginator:
    def __init__(self,client,operation):self.client,self.operation=client,operation
    def paginate(self,**kw):
        assert kw['Prefix']==self.client.prefix
        return self.client.pages[self.operation]
class Client:
    def __init__(self,prefix,objects,uploads=()):
        self.prefix=prefix
        self.pages={'list_objects_v2':objects,'list_multipart_uploads':[{'Uploads':uploads}]}
    def get_paginator(self,operation):return Paginator(self,operation)
class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.workspace=str(uuid.uuid4());self.prefix='workspaces/'+uuid.UUID(self.workspace).hex+'/'
        self.project=str(uuid.uuid4());self.a=self.prefix+'a'*64;self.b=self.prefix+'b'*64
    def test_cold_and_retained_objects_both_count(self):
        c=Client(self.prefix,[{'Contents':[{'Key':self.a,'Size':10}]},{'Contents':[{'Key':self.b,'Size':20}]}])
        out=inventory_private_r2(c,'bucket',self.workspace,object_projects={self.a:self.project})
        self.assertEqual((out.total,out.objects,out.unattributed_bytes),(30,2,20))
        self.assertEqual(out.project_bytes,{self.project:10})
    def test_pending_multipart_blocks(self):
        c=Client(self.prefix,[],uploads=[{'Key':self.a}])
        with self.assertRaises(QuotaError):inventory_private_r2(c,'bucket',self.workspace,object_projects={})
    def test_foreign_key_fails(self):
        c=Client(self.prefix,[{'Contents':[{'Key':'foreign','Size':5}]}])
        with self.assertRaises(QuotaError):inventory_private_r2(c,'bucket',self.workspace,object_projects={})
    def test_duplicate_fails(self):
        c=Client(self.prefix,[{'Contents':[{'Key':self.a,'Size':5},{'Key':self.a,'Size':5}]}])
        with self.assertRaises(QuotaError):inventory_private_r2(c,'bucket',self.workspace,object_projects={})
