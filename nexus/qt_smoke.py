"""Real Qt startup/navigation smoke test, run before packaging."""
import os, sys
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from .qt_ui import QApplication, Window
from .ui_state import CHAT_MODES

def main():
    app=QApplication.instance() or QApplication([])
    errors=[]
    previous=sys.excepthook
    sys.excepthook=lambda typ,value,tb: errors.append(value)
    w=Window()
    try:
        w.show(); app.processEvents()
        assert w.isVisible()
        for name,page in w.pages.items():
            w.show_page(name); app.processEvents()
            assert w.stack.currentWidget() is page
        w.timer.stop()
        for theme in ("light","dark"):
            w.apply_theme(theme,persist=False); app.processEvents()
            assert app.property("nexus_theme")==theme
            assert not w.grab().isNull()
        w.apply_theme(w.cfg().get("ui_theme","dark"),persist=False)
        w.metrics.add(dict(kind='plan',run='qt-smoke'))
        w.metrics.add(dict(kind='eval',iteration=0,train=4,val=4.2))
        w.metrics.add(dict(kind='step',iteration=1,loss=3.9))
        w.metrics.add(dict(kind='step',iteration=2,loss=3.8))
        for page,graph in [('Обучение',w.loss),('Самообучение',w.auto_loss)]:
            w.show_page(page); app.processEvents()
            assert not graph.grab().isNull()
        w.auto['enabled']=False; w.busy.add('Сбор знаний'); w.sync_controls()
        assert not w.auto_start.isEnabled() and not w.auto_stop.isEnabled()
        w.busy.discard('Сбор знаний'); w.sync_controls()
        assert w.auto_start.isEnabled()
        w.new_chat(); assert w.heading.text()=='Чат'
        assert [w.chat_mode_box.itemData(i) for i in range(w.chat_mode_box.count())] == list(CHAT_MODES), 'Chat modes mismatch'
        assert w.chat_mode_box.currentData() == 'standard', 'Native chat must be selected'
        assert w.chat_send.isEnabled(), 'Send disabled while idle'
        w.busy.add('Сбор знаний'); w.sync_controls()
        assert not w.chat_send.isEnabled()
        w.busy.discard('Сбор знаний'); w.sync_controls()
        assert w.chat_send.isEnabled()
        w.resize(820,600); app.processEvents(); assert not w.chat.grab().isNull()
        w.show_page('Мониторинг'); w.resource_history.add(30,40,None); app.processEvents(); assert not w.resource_graph.grab().isNull() 
        w.timer.stop()
        assert not errors, errors
    finally:
        w.close(); app.processEvents(); sys.excepthook=previous
    print('Qt startup and navigation: PASS')
if __name__=='__main__': main()
