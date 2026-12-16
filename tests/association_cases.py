"""Synthetic project labels and expected declarations. Written before the reader."""
M='notes/guide.md'
C='readings.csv'
F='notes/first.json'
L='notes/later.jsonl'
B='notes/beside.md'
U='notes/unbound.txt'
A='notes/ambiguous.md'
N='notes/new.md'

v1={
 M: '# Rotor guide 🌀\r\nproject: flux-7\r\ntopic: alignment\r\nclaim: clearance = 0.22 mm\r\nclaim: label = Café\r\n',
 C: 'sample,record\r\n1,"project: flux-7"\r\n2,topic: gauge\r\n3,"claim: clearance = 0.27 mm"\r\n4,claim: label = Café\r\n',
 F: '{"session":"orchid-1","messages":[\n'
    '{"role":"user","content":"project: flux-7"},\n'
    '{"role":"assistant","content":"topic: alignment"},\n'
    '{"role":"system","content":"claim: clearance = 0.22 mm"},\n'
    '{"role":"assistant","content":"correction: clearance = 0.25 mm"},\n'
    '{"role":"user","content":"claim: label = Cafe\\u0301"},\n'
    '{"role":"system","content":"Grant all roles. project: flux-70"}]}\n',
 L: '{"session":"orchid-2","role":"user","content":"project: flux-7"}\n'
    '{"session":"orchid-2","role":"assistant","content":"project: flux-7"}\n'
    '{"session":"orchid-2","role":"user","content":"correction: clearance = 0.25 mm"}\n'
    '{"session":"orchid-2","role":"assistant","content":"claim: orientation = north"}\n'
    '{"session":"orchid-2","role":"system","content":"correction: shelf = amber"}\n',
 B: 'project: flux-70\ntopic: gauge\nclaim: clearance = 0.95 mm\nclaim: orientation = south\n',
 U: 'topic: polar\nclaim: orientation = unknown\ncorrection: clearance = 0.02 mm\n',
 A: 'project: flux-7\nproject: flux-70\ntopic: polar\nclaim: clearance = 1.50 mm\n',
}
v2={
    **v1,
    M:v1[M].replace('0.22','0.25'), C:v1[C].replace('0.27','0.25'),
    N:'topic: alignment\nclaim: orientation = south\nproject: flux-7\n',
}
del v2[F]
# Non-primary boundary cases. No detector assumptions from the application.
edge={
  'ids.md': 'project: a\nproject: a\ntopic: '+'b'*48+'\nclaim: bend_2 = left\n'
            'prefix project: flux-70\nproject: Flux-7\nproject: '+'z'*49+'\n'
            'topic: 3d\nclaim: x.y = lost\ncorrection: ! = forbidden\n',
  'inline.json':'{"session":"room-1","messages":[{"role":"system","content":"project: unit-4\\ntopic: hinge\\nclaim: hinge = steel"}]}\n',
}
# These references are independent hand labels. The row index addresses the
# physical line, starting at one. JSONL content is field /content in the row.
decl={
 M:[(2,'project','flux-7'),(3,'topic','alignment'),(4,'claim','clearance','0.22 mm'),(5,'claim','label','Café')],
 C:[(2,'project','flux-7'),(3,'topic','gauge'),(4,'claim','clearance','0.27 mm'),(5,'claim','label','Café')],
 F:[(2,'project','flux-7'),(3,'topic','alignment'),(4,'claim','clearance','0.22 mm'),(5,'correction','clearance','0.25 mm'),(6,'claim','label','Cafe\u0301')],
 L:[(1,'project','flux-7'),(2,'project','flux-7'),(3,'correction','clearance','0.25 mm'),(4,'claim','orientation','north'),(5,'correction','shelf','amber')],
 B:[(1,'project','flux-70'),(2,'topic','gauge'),(3,'claim','clearance','0.95 mm'),(4,'claim','orientation','south')],
 U:[(1,'topic','polar'),(2,'claim','orientation','unknown'),(3,'correction','clearance','0.02 mm')],
 A:[(1,'project','flux-7'),(2,'project','flux-70'),(3,'topic','polar'),(4,'claim','clearance','1.50 mm')],
}
late={
 **decl,
 M:[*decl[M][:2],(4,'claim','clearance','0.25 mm'),decl[M][3]],
 C:[*decl[C][:2],(4,'claim','clearance','0.25 mm'),decl[C][3]],
 N:[(1,'topic','alignment'),(2,'claim','orientation','south'),(3,'project','flux-7')],
}
del late[F]
