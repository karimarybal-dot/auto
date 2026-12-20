import time
from unittest import TestCase
from unittest.mock import patch
import vk_manual as vk

ME={'phones':True,'remaining':3}
OK={'status':'found','phones':['+70000000000'],'repeat':False}

class ManualTests(TestCase):
    def test_links(self):
        self.assertEqual(vk.profile('vk.ru/id334543'),'id334543')
        self.assertEqual(vk.profile('https://m.vk.com/id42?x=1'),'id42')
        self.assertFalse(vk.profile('fake.vk.ru/id334543'))
    def test_limits(self):
        for info in ({'phones':False,'remaining':4},{'phones':True,'remaining':0},{}):
            with patch.object(vk,'request',return_value=info) as api:
                self.assertRaises(vk.Notice,vk.Manual().run,'test','id2',True)
                api.assert_called_once_with('test')
    def test_status(self):
        for status in ('denied','quota','busy','already_checked','not_found','found'):
            with patch.object(vk,'request',side_effect=[ME,dict(OK,status=status,repeat=True)]):
                self.assertNotIn('+700',vk.Manual().run('test','id2',True))
    def test_retry(self):
        with patch.object(vk,'request',side_effect=[ME,TimeoutError(),OK,ME,OK]) as api:
            client=vk.Manual()
            for _ in range(2):
                self.assertEqual(client.run('test','vk.ru/id2',True),OK['phones'][0])
            self.assertEqual(api.call_args_list[1],api.call_args_list[2])
            self.assertNotEqual(api.call_args_list[2],api.call_args_list[4])
            self.assertRegex(api.call_args.args[2],r'^[a-f0-9]{32}$')
    def test_conflict(self):
        with patch.object(vk.http.client,'HTTPSConnection') as conn:
            response=conn.return_value.getresponse.return_value
            response.status=409
            response.read.return_value=b'{"message":"busy secret-test"}'
            with self.assertRaises(vk.Notice) as caught:
                vk.request('secret-test','id42','a'*32)
            self.assertIn('409',str(caught.exception))
            self.assertNotIn('secret-test',str(caught.exception))
            args=conn.return_value.request.call_args.args
            self.assertEqual(args[0:2],('POST','/api/external/social'))
            self.assertEqual(args[3]['Idempotency-Key'],'a'*32)
            self.assertEqual(args[3]['X-Api-Key'],'secret-test')
    def test_window(self):
        import app
        from tkinter import ttk
        r=app.tk.Tk()
        r.withdraw()
        try:
            with patch('directory.Directory.restore'),patch.object(vk,'request',side_effect=[ME,ME,OK]) as api:
                a=app.App(r)
                tabs=r.winfo_children()[0]
                self.assertEqual([tabs.tab(i,'text') for i in range(2)],['ParticipantLab','VK-Check'])
                tabs.select(1)
                r.update()
                card=tabs.winfo_children()[1].winfo_children()[0]
                key,link=[w for w in card.winfo_children() if isinstance(w,ttk.Entry)]
                output=next(w for w in card.winfo_children() if isinstance(w,app.tk.Text))
                self.assertFalse(link.get())
                api.assert_not_called()
                key.insert(0,'test')
                link.insert(0,'vk.ru/id2')
                for title in ['Проверить ключ','Найти номер','Очистить поля']:
                    button=next(w for w in card.winfo_children() if 'text' in w.keys() and w.cget('text')==title)
                    button.invoke()
                    for i in range(100):
                        r.update()
                        if str(key['state'])=='normal':break
                        time.sleep(.01)
                    if title=='Найти номер':
                        self.assertIn('+700',output.get('1.0','end'))
                        self.assertNotIn('+700',a.output.get('1.0','end'))
                self.assertFalse(key.get() or link.get() or output.get('1.0','end').strip())
                self.assertEqual(api.call_count,3)
        finally:
            r.destroy()

