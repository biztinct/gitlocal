import re
from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from .conversation import Conversation


class LibraryDocument(models.Model):
    _inherit = 'pb.huddle.doc'
    pinned = fields.Boolean()
    collection = fields.Char(size=60)
    previous_id = fields.Many2one('pb.huddle.doc',ondelete='set null')
    goal_id = fields.Many2one('pb.huddle.goal',ondelete='set null')
    pillar_key = fields.Char()


class Library(models.AbstractModel):
    _inherit = 'pb.huddle.api'
    _PUBLIC = (*Conversation._PUBLIC,'file_details','file_search','file_source')

    def _ser_doc(self, doc):
        return dict(super()._ser_doc(doc),pinned=doc.pinned,collection=doc.collection or '',
                    previous_id=doc.previous_id.id,goal_id=doc.goal_id.id,pillar_key=doc.pillar_key or '')

    def _op_file_details(self, room_id, doc_id, pinned=False, collection='', previous_id=False,
                         goal_id=False, pillar_key=''):
        member = self._member(room_id,lock=True)
        doc = self._in_room('doc',doc_id,member)
        if member.role!='admin' and doc.sender_id!=member:
            raise AccessError(_('Ask the sender or a room admin to organise this file.'))
        previous = self._in_room('doc',previous_id,member) if previous_id else self._rows('doc')
        if previous and previous.id >= doc.id:
            raise UserError(_('Choose an earlier file.'))
        goal = self._in_room('goal',goal_id,member) if goal_id else self._rows('goal')
        if pillar_key and not self._rows('brief').search_count([('room_id','=',member.room_id.id),
            ('current','=',True),('kind','=','strategy'),('key','=',self._text(pillar_key,64))]):
            raise UserError(_('Choose an existing strategy point.'))
        doc.write(dict(pinned=pinned is True,collection=self._text(collection,60) if collection else False,
                       previous_id=previous.id,goal_id=goal.id,pillar_key=pillar_key or False))
        self._change(doc)
        return self._ser_doc(doc)

    def _file_text(self, doc):
        if doc.state not in ('read','part') or not self._doc_readable(doc):
            return []
        if doc.kind == 'photo':
            text = '\n'.join([doc.summary or '',*(f.text for f in doc.find_ids if f.text and f.state!='void')])
            return [{'label':_('Photo notes'), 'text':text}] if text.strip() else []
        return doc.places or []

    def _op_file_search(self,room_id,query):
        member = self._member(room_id)
        needle = self._text(query,100).casefold()
        docs = self._rows('doc').search([('room_id','=',member.room_id.id)])
        return [d.id for d in docs if needle in ' '.join([d.name,d.sender_id.user_id.name,
                d.collection or '',str(d.create_date.date())]).casefold() or
                any(needle in p['text'].casefold() for p in self._file_text(d))]

    def _op_file_source(self,room_id,doc_id,number):
        member = self._member(room_id)
        doc = self._in_room('doc',doc_id,member)
        places = self._file_text(doc)
        if type(number) is not int or not 0 <= number < len(places):
            raise UserError(_('These words are unavailable.'))
        return places[number]

    def _file_material(self,room,question,docs):
        # Bound evidence per question and per excerpt. Never cache these on a phone.
        words = set(re.findall(r'\w{3,}',question.casefold()))
        candidates=[]
        for doc in docs:
            for i,place in enumerate(self._file_text(doc)):
                text=place['text']
                for j in range(0,min(120000,len(text)),1200):
                    block=text[j:j+1200]
                    score=len(words.intersection(re.findall(r'\w+',block.casefold())))
                    candidates.append((score,doc.id,i,j,block,place['label']))
        result, chips = {}, {}
        pool=sorted(candidates,key=lambda r:-r[0])
        # Give each version space before taking further ranked passages.
        selected=[]
        for doc in docs if len(docs)<=2 else []:
            first=next((p for p in pool if p[1]==doc.id),None)
            if first:
                selected.append(first)
        firsts=list(selected)
        selected.extend(p for p in pool if p not in firsts)
        checked=set()
        for score,did,i,j,block,label in selected[:16]:
            doc=docs.browse(did)
            if did not in checked:
                if not self._doc_readable(doc,fresh=True):
                    return {},{}
                checked.add(did)
            key='f%d_%d_%d'%(did,i,j)
            result[key]=dict(type='file',file=doc.name,place=label,text=block)
            chips[key]=dict(kind='doc',id=did,number=i,label=doc.name+' · '+label)
        return result,chips
