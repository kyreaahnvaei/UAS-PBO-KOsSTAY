from PyQt5 import QtWidgets, QtCore
from PyQt5.QtWidgets import QMessageBox, QTableWidgetItem

def info(parent,msg): QMessageBox.information(parent,'KosStay',str(msg))
def error(parent,msg): QMessageBox.critical(parent,'KosStay - Kesalahan',str(msg))
def confirm(parent,msg): return QMessageBox.question(parent,'Konfirmasi',msg,QMessageBox.Yes|QMessageBox.No)==QMessageBox.Yes

def fill_table(table, rows, columns):
    table.setRowCount(0); table.setColumnCount(len(columns)); table.setHorizontalHeaderLabels([c[1] for c in columns])
    for rowdata in rows:
        r=table.rowCount(); table.insertRow(r)
        for c,(key,_) in enumerate(columns):
            val=rowdata.get(key,'')
            item=QTableWidgetItem('' if val is None else str(val))
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            table.setItem(r,c,item)
    table.resizeColumnsToContents(); table.horizontalHeader().setStretchLastSection(True)

def selected_id(table,col=0):
    r=table.currentRow()
    if r<0: return None
    item=table.item(r,col)
    try: return int(item.text()) if item else None
    except ValueError: return None
