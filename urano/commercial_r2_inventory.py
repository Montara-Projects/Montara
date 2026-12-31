"""C4: read physical private R2 usage by trusted workspace, not catalogue rows.

The broker must acquire its workspace lock and prevent new uploads/checkpoints
during inventory + ledger reconciliation. This reader does not authorize HTTP
requests or determine ownership. Unidentified retained objects count against
account capacity, even if no current project catalogue references them.
"""
from dataclasses import dataclass, field
import re, uuid
from urano.commercial_owner_ledger import identity, byte_count, QuotaError

@dataclass(frozen=True)
class RemoteInventory:
    total: int
    objects: int
    project_bytes: dict
    unattributed_bytes: int
    object_sizes: dict = field(default_factory=dict)

def inventory_private_r2(client,bucket,workspace,*,object_projects):
    workspace=identity(workspace)
    prefix='workspaces/'+uuid.UUID(workspace).hex+'/'
    # Only server-verified catalogue associations are accepted, and all actual
    # physical objects are included even if historical versions lost association.
    if not isinstance(object_projects,dict):raise ValueError("Invalid catalogue association")
    for key,project in object_projects.items():
        if not isinstance(key,str) or not re.fullmatch(re.escape(prefix)+r'[0-9a-f]{64}',key):
            raise ValueError("Foreign catalogue object")
        identity(project)
    for page in client.get_paginator('list_multipart_uploads').paginate(Bucket=bucket,Prefix=prefix):
        if page.get('Uploads'):raise QuotaError("Unsettled R2 multipart uploads")
    total=0;count=0;by_project={};seen=set();sizes={}
    for page in client.get_paginator('list_objects_v2').paginate(Bucket=bucket,Prefix=prefix):
        for obj in page.get('Contents',[]):
            key=obj['Key']
            if not re.fullmatch(re.escape(prefix)+r'[0-9a-f]{64}',key) or key in seen:
                raise QuotaError("Unexpected R2 inventory key")
            seen.add(key);size=byte_count(obj['Size']);sizes[key]=size;total=byte_count(total+size);count+=1
            project=object_projects.get(key)
            if project is not None:by_project[project]=by_project.get(project,0)+size
    return RemoteInventory(total,count,by_project,total-sum(by_project.values()),sizes)
