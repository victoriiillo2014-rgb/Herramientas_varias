# encoding: utf-8

from pywinauto_recorder.player import *


with UIPath(u"Prueba UIA · Pywinauto Recorder||Window"):
	click(u"||Pane")
	click(u"||Pane")
	drag_and_drop(u"||Pane", u"Cambiador||Window->Elegir imagen||Window->||Pane->Vista de carpetas Shell||Pane->Vista Elementos||List->Barra de desplazamiento vertical||ScrollBar->Posición||Thumb~Absolute_UIPath")

with UIPath(u"Cambiador||Window"):
	with UIPath(u"Elegir imagen||Window"):
		click(u"||Pane->Vista de carpetas Shell||Pane->Vista Elementos||List->Barra de desplazamiento vertical||ScrollBar->Posición||Thumb")
	click(u"Elegir imagen||Window->Abrir||Button")
	with UIPath(u"Seleccionar zona de 1. PERSONA||Window->||Pane->||Pane"):
		drag_and_drop(u"||Pane#[1,0]", u"||Pane#[1,0]")
		click(u"||Pane#[0,6]")
		click(u"||Pane#[0,6]")
	click(u"Seleccionar zona de 1. PERSONA||Window->||Pane->||Pane->||Pane#[0,6]")
	with UIPath(u"Elegir imagen del Catalogador||Window->||Pane->Vista de carpetas Shell||Pane->Vista Elementos||List"):
		click(u"09ef87fe-901f-4c9c-9ecc-39adf7d3360f_3||ListItem")
		mouse_wheel(-2.0)
	double_click(u"Elegir imagen del Catalogador||Window->||Pane->Vista de carpetas Shell||Pane->Vista Elementos||List->73b16470_2||ListItem")
	with UIPath(u"||Pane->||Pane->||Pane->||Pane->||Pane"):
		click(u"||Pane#[3,1]")

with UIPath(u"Conmutador de tareas||List"):
	click(u"Prueba UIA · Pywinauto Recorder||ListItem#[0,0]")
