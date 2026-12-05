"""Editable Chen ER diagrams for the market proposal."""
import json


def escaped(s):
    return s.replace('_', r'\_')


class Diagram:
    def __init__(self, name, tables):
        self.name = name
        self.tables = tables
        self.nodes = {}
        self.attributes = []
        self.lines = [r'''\begin{tikzpicture}[x=1cm,y=1cm,
e/.style={draw,fill=white,minimum width=2.95cm,minimum height=.68cm,inner sep=2.3pt,align=center,font=\sffamily\bfseries\fontsize{8.8}{10}\selectfont},
r/.style={diamond,draw,fill=white,aspect=2.15,inner sep=2.4pt,align=center,font=\sffamily\fontsize{8.0}{9.2}\selectfont},
a/.style={ellipse,draw,fill=white,inner xsep=2.6pt,inner ysep=2.0pt,minimum height=.58cm,align=center,font=\sffamily\fontsize{8.2}{9.2}\selectfont},
c/.style={fill=white,inner sep=1.1pt,font=\fontsize{8.1}{9.3}\selectfont}]
''']

    def entity(self, node, table, x, y, reference=False):
        self.nodes[node] = table
        self.lines.append(r'\node[e] ('+node+') at '+f'({x},{y})'+' {'+escaped(table)+'};')

    def relationship(self, node, name, x, y):
        self.nodes[node] = name
        label = escaped(name)
        if len(name) > 13 and '_' in name:
            a, b = name.rsplit('_', 1)
            label = escaped(a)+r'\_\\'+escaped(b)
        self.lines.append(r'\node[r] ('+node+') at '+f'({x},{y})'+' {'+label+'};')

    def attr(self, node, field, x, y, *, multi=False, derived=False, key=None):
        table = self.nodes[node]
        fields = self.tables.get(table, [])
        row = next((r for r in fields if r[0] == field), None)
        if key is None:
            key = bool(row and 'PK' in row[3] and 'FK ' not in row[3])
        style = 'a'
        if multi:
            style += ',double,double distance=1.25pt'
        if derived:
            style += ',dashed'
        label = escaped(field)
        if len(field) > 14 and '_' in field:
            a, b = field.rsplit('_', 1)
            label = escaped(a)+r'\_\\'+escaped(b)
        if key:
            label = r'\underline{'+label+'}'
        attr_id = f'{node}Attr{len(self.attributes)}'
        self.lines.append(r'\node['+style+'] ('+attr_id+') at '+f'({x},{y})'+' {'+label+'};')
        self.lines.append(r'\draw ('+node+') -- ('+attr_id+');')
        self.attributes.append({'owner': table, 'field': field, 'key': key, 'multi': multi, 'derived': derived})

    def attrs(self, node, placements):
        for field, x, y in placements:
            self.attr(node, field, x, y, derived=field in ['Remaining_qty', 'Total_amount'])

    def draw(self, path):
        self.lines.append(r'\draw '+path+';')

    def cardinality(self, text, x, y):
        self.lines.append(r'\node[c] at '+f'({x},{y})'+' {'+text+'};')

    def write(self, folder):
        (folder / self.name).write_text('\n'.join(self.lines+[r'\end{tikzpicture}']), encoding='utf-8')
        return self.attributes


def generate_er_diagrams(tables, folder):
    t = {name: fields for name, meaning, fields in tables}
    diagrams = []

    d = Diagram('er_accounts.tex', t)
    d.entity('u', 'APP_USER', 4, 4.5)
    d.entity('v', 'VENDOR_PROFILE', 13.2, 4.5)
    d.relationship('owns', 'OWNS', 8.6, 4.5)
    d.attrs('u', [('User_id',1.3,6.4),('User_name',4,7.0),('Email',6.7,6.4),
                  ('Password_hash',1.3,2.6),('Status',4,2.0)])
    d.attr('u','Role',6.7,2.6,multi=True)
    d.attrs('v', [('Vendor_id',13.2,7.0),('Brand_name',10.5,6.2),('Description',16,6.2),
                  ('Phone',10.5,2.8),('Status',16,2.8)])
    d.draw('(u.east) -- (owns.west) (owns.east) -- (v.west)')
    d.cardinality('(0,1)',6.0,4.85)
    d.cardinality('(1,1)',11.15,4.85)
    diagrams.append(d)

    d = Diagram('er_events.tex', t)
    d.entity('v','VENUE',4,7.8)
    d.entity('m','MARKET_EVENT',13.2,7.8)
    d.entity('s','EVENT_SESSION',13.2,2.2)
    d.relationship('venue','HOSTS',8.6,7.8)
    d.relationship('session','HAS_SESSION',13.2,4.7)
    d.attrs('v',[('Venue_id',4,10.1),('Venue_name',1.3,9.3),('Postal_code',6.7,9.3),
                 ('Address',1.3,6.2),('Status',6.7,6.2)])
    d.attrs('m',[('Market_id',10.5,10.0),('Market_name',10.5,8.65),('Description',10.5,6.95),
                 ('Application_start',10.5,5.6),('Start_date',16,10.0),('End_date',16,8.65),
                 ('Application_end',16,6.95),('Status',16,5.6)])
    d.attrs('s',[('Session_id',10.5,3.7),('Session_date',16,3.7),
                 ('Start_time',10.5,.6),('End_time',16,.6)])
    d.draw('(v.east) -- (venue.west) (venue.east) -- (m.west)')
    d.draw('(m.south) -- (session.north) (session.south) -- (s.north)')
    d.cardinality('(0,N)',6.0,8.15)
    d.cardinality('(1,1)',11.15,8.15)
    d.cardinality('(0,N)',13.75,6.6)
    d.cardinality('(1,1)',13.75,3.2)
    diagrams.append(d)

    d = Diagram('er_registration.tex', t)
    d.entity('v','VENDOR_PROFILE',4,9,True)
    d.attr('v','Vendor_id',4,10.4)
    d.entity('m','MARKET_EVENT',13.2,9,True)
    d.attr('m','Market_id',13.2,10.4)
    d.entity('a','BOOTH_APPLICATION',4,5)
    d.entity('b','BOOTH',13.2,5)
    d.entity('x','BOOTH_ASSIGNMENT',8.6,.6)
    d.attrs('a',[('Application_id',1.2,7.2),('Apply_time',1.2,5.8),
                 ('Application_note',1.2,4.2),('Status',1.2,2.8)])
    d.attrs('b',[('Booth_id',16,8),('Booth_no',16,6.5),('Area',16,5),
                 ('Rental_fee',16,3.5),('Status',16,2)])
    d.attrs('x',[('Assignment_id',8.6,-1.1),('Assigned_time',5.4,-.6),('Status',11.8,-.6)])
    d.relationship('submit','SUBMITS',4,7)
    d.relationship('receive','RECEIVES',8.6,7)
    d.relationship('has','HAS_BOOTH',13.2,7)
    d.relationship('forapp','RESULTS_IN',6.3,2.7)
    d.relationship('forbooth','USES',10.9,2.7)
    d.draw('(v.south) -- (submit.north) (submit.south) -- (a.north)')
    d.draw('(m.south west) -- (receive.north east) (receive.south west) -- (a.north east)')
    d.draw('(m.south) -- (has.north) (has.south) -- (b.north)')
    d.draw('(a.south east) -- (forapp.north west) (forapp.south east) -- (x.north west)')
    d.draw('(b.south west) -- (forbooth.north east) (forbooth.south west) -- (x.north east)')
    for label,x,y in [('(0,N)',4.55,8.1),('(1,1)',4.55,6),('(0,N)',11.3,8.25),
                       ('(1,1)',5.85,5.85),('(0,N)',13.75,8.1),('(1,1)',13.75,6),
                       ('(0,N)',5.65,4.2),('(1,1)',7.1,1.4),('(0,N)',11.55,4.2),('(1,1)',10.1,1.4)]:
        d.cardinality(label,x,y)
    diagrams.append(d)

    d = Diagram('er_products.tex', t)
    d.entity('c','PRODUCT_CATEGORY',4,5)
    d.entity('p','PRODUCT',13.2,5)
    d.entity('v','VENDOR_PROFILE',4,1,True)
    d.attrs('c',[('Category_id',1.3,6.6),('Category_name',1.3,3.4)])
    d.attrs('p',[('Product_id',13.2,7.4),('Product_name',10.5,6.6),('Description',16,6.6),
                 ('Base_price',13.2,2.6),('Status',16,3.4)])
    d.attr('v','Vendor_id',1.3,1)
    d.relationship('class','CLASSIFIES',8.6,5)
    d.relationship('own','OFFERS',8.6,1)
    d.draw('(c.east) -- (class.west) (class.east) -- (p.west)')
    d.draw('(v.east) -- (own.west) (own.north east) -- (p.south west)')
    d.cardinality('(0,N)',6.3,5.55)
    d.cardinality('(1,1)',11.15,5.35)
    d.cardinality('(0,N)',6,1.35)
    d.cardinality('(1,1)',11.3,4.1)
    diagrams.append(d)

    d = Diagram('er_sales.tex', t)
    d.entity('u','APP_USER',4,8.2,True)
    d.attr('u','User_id',4,9.6)
    d.entity('o','CUSTOMER_ORDER',13.2,8.2)
    d.attrs('o',[('Order_id',13.2,10),('Order_time',16,10),
                 ('Completed_time',6.85,10),('Cancelled_time',10.25,10),('Status',16,8.7),
                 ('Total_amount',16,7.4),('Request_token',16,6.1)])
    d.entity('p','PRODUCT',4,2.2,True)
    d.attr('p','Product_id',1.3,2.2)
    d.entity('x','BOOTH_ASSIGNMENT',13.2,2.2,True)
    d.attr('x','Assignment_id',16,1.0)
    d.relationship('place','PLACES',8.6,8.2)
    d.relationship('item','ORDER_ITEM',8.6,5.2)
    d.relationship('receive','RECEIVES',13.2,5.2)
    d.relationship('stock','INVENTORY',8.6,2.2)
    d.attrs('item',[('Unit_price',5.8,5.2),('Qty',10.6,4.2)])
    d.attrs('stock',[('Stocked_qty',5.4,.3),('Remaining_qty',11.8,.3),
                     ('Selling_price',7.2,-1),('Status',10,-1)])
    d.draw('(u.east) -- (place.west) (place.east) -- (o.west)')
    d.draw('(o.south west) -- (item.north east) (item.south west) -- (p.north east)')
    d.draw('(o.south) -- (receive.north) (receive.south) -- (x.north)')
    d.draw('(p.east) -- (stock.west) (stock.east) -- (x.west)')
    for label,x,y in [('(0,N)',6,8.55),('(1,1)',11.15,8.55),('(1,N)',11.2,7.35),
                       ('(0,N)',5.8,3.25),('(1,1)',13.75,6.75),('(0,N)',13.75,3.5),
                       ('(0,N)',6,2.55),('(0,N)',11.1,2.55)]:
        d.cardinality(label,x,y)
    diagrams.append(d)

    d = Diagram('er_resources.tex', t)
    d.entity('s','SPONSOR',4,7.5)
    d.attrs('s',[('Sponsor_id',4,9.3),('Sponsor_name',1.2,10.4),('Contact_name',1.2,9.1),
                 ('Phone',1.2,7.8),('Email',1.2,6.5),('Status',1.2,5.2)])
    d.entity('e','EQUIPMENT',4,2)
    d.attrs('e',[('Equipment_id',1.2,3.8),('Equipment_name',1.2,3.0),
                 ('Total_qty',1.2,1.2),('Status',1.2,-.1)])
    d.entity('m','MARKET_EVENT',13.2,5,True)
    d.attr('m','Market_id',16,5)
    d.entity('u','APP_USER',13.2,0,True)
    d.attr('u','User_id',16,0)
    d.relationship('sponsor','EVENT_SPONSOR',8.6,6.2)
    d.relationship('equipment','EVENT_EQUIPMENT',8.6,3.1)
    d.relationship('staff','STAFF_ASSIGNMENT',13.2,2.5)
    d.attrs('sponsor',[('Sponsor_amount',8.6,9.4),('Sponsor_content',11.5,8.2)])
    d.attr('equipment','Qty',8.6,.5)
    d.attr('staff','Duty',16,2.5)
    d.draw('(s.south east) -- (sponsor.north west) (sponsor.south east) -- (m.north west)')
    d.draw('(e.east) -- (equipment.west) (equipment.north east) -- (m.south west)')
    d.draw('(m.south) -- (staff.north) (staff.south) -- (u.north)')
    for label,x,y in [('(0,N)',5.8,7.05),('(0,N)',11.3,5.8),('(0,N)',6,2.3),
                       ('(0,N)',11.25,4.1),('(0,N)',13.75,3.85),('(0,N)',13.75,1.15)]:
        d.cardinality(label,x,y)
    diagrams.append(d)

    manifest = []
    for d in diagrams:
        attributes=d.write(folder)
        manifest.append({'file':d.name,'attributes':attributes})
    # Every non-FK scalar column has an oval. Role comes from a multivalued
    # attribute. All FK columns are represented by their conceptual links.
    drawn={(a['owner'],a['field']) for d in manifest for a in d['attributes']}
    expected={(name,row[0]) for name,meaning,rows in tables for row in rows if 'FK ' not in row[3]}
    expected.remove(('USER_ROLE','Role'))
    expected.add(('APP_USER','Role'))
    assert expected <= drawn,sorted(expected-drawn)
    (folder/'erd_attribute_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return manifest
