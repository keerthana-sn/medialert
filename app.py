from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, csv, io, smtplib, ssl
from datetime import datetime, date, timedelta
from functools import wraps

BASE_DIR=os.path.abspath(os.path.dirname(__file__))
DB_PATH=os.path.join(BASE_DIR,'database.db')
UPLOAD_FOLDER=os.path.join(BASE_DIR,'static','uploads')
app=Flask(__name__); app.secret_key='meditrack-secret'; app.config['UPLOAD_FOLDER']=UPLOAD_FOLDER

def conn():
    c=sqlite3.connect(DB_PATH); c.row_factory=sqlite3.Row; return c

def today(): return date.today()
def parse_date(v): return datetime.strptime(v,'%Y-%m-%d').date() if v else None

def settings_row():
    with conn() as db: r=db.execute('SELECT * FROM app_settings WHERE id=1').fetchone()
    return dict(r) if r else {}

def status_for(expiry, qty):
    exp=parse_date(expiry); days=(exp-today()).days if exp else 9999; qty=int(qty or 0); th=settings_row().get('low_stock_threshold',10)
    if days<0: return 'Expired','danger',days
    if days<=7: return 'Critical','danger',days
    if days<=30: return 'Near Expiry','warning',days
    if qty<=th: return 'Low Stock','warning',days
    return 'Safe','success',days

def login_required(role=None):
    def wrap(fn):
        @wraps(fn)
        def inner(*a,**k):
            if 'user_id' not in session: flash('Please login first.','warning'); return redirect(url_for('login_choice'))
            if role and session.get('role')!=role: flash('Only admin can use this page.','danger'); return redirect(url_for('dashboard'))
            return fn(*a,**k)
        return inner
    return wrap

def init_db():
    os.makedirs(UPLOAD_FOLDER,exist_ok=True)
    with conn() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT,phone TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,contact_person TEXT,phone TEXT,email TEXT,address TEXT,gst_no TEXT,trust_score INTEGER,license_status TEXT,delivery_rating INTEGER,notes TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS medicines(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,category TEXT,manufacturer TEXT,batch_no TEXT,mfg_date TEXT,expiry_date TEXT,quantity INTEGER,unit TEXT,purchase_price REAL,selling_price REAL,supplier_id INTEGER,supplier TEXT,image TEXT,barcode TEXT,notes TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS activities(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT,type TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS disposals(id INTEGER PRIMARY KEY AUTOINCREMENT,medicine_id INTEGER,medicine_name TEXT,quantity INTEGER,reason TEXT,disposal_date TEXT,disposed_by TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY AUTOINCREMENT,medicine_id INTEGER,medicine_name TEXT,supplier_id INTEGER,supplier_name TEXT,quantity INTEGER,purchase_price REAL,purchase_date TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS app_settings(id INTEGER PRIMARY KEY CHECK(id=1),alert_email TEXT,alert_phone TEXT,smtp_email TEXT,smtp_password TEXT,email_enabled INTEGER DEFAULT 0,sms_enabled INTEGER DEFAULT 0,low_stock_threshold INTEGER DEFAULT 10,alert_days_1 INTEGER DEFAULT 30,alert_days_2 INTEGER DEFAULT 7);
        ''')
        if db.execute('SELECT COUNT(*) c FROM app_settings').fetchone()['c']==0: db.execute('INSERT INTO app_settings(id,low_stock_threshold,alert_days_1,alert_days_2) VALUES(1,10,30,7)')
        if db.execute('SELECT COUNT(*) c FROM users').fetchone()['c']==0:
            db.execute('INSERT INTO users(name,email,password,role,phone) VALUES(?,?,?,?,?)',('Admin Demo','admin@demo.com',generate_password_hash('admin123'),'admin','9876543210'))
            db.execute('INSERT INTO users(name,email,password,role,phone) VALUES(?,?,?,?,?)',('Staff Demo','staff@demo.com',generate_password_hash('staff123'),'staff','9876543211'))
        if db.execute('SELECT COUNT(*) c FROM suppliers').fetchone()['c']==0:
            sups=[('Apollo Distributors','Ramesh Kumar','9876543201','apollo@example.com','Bengaluru','29ABCDE1234F1Z5',96,'Verified',5,'Trusted branded medicine supplier'),('MedPlus Suppliers','Anita Rao','9876543202','medplus@example.com','Mysuru','29FGHIJ5678K1Z2',91,'Verified',5,'Reliable billing and fast delivery'),('HealthPlus Pharma','Suresh Gowda','9876543203','healthplus@example.com','Doddaballapur','29LMNOP9012Q1Z8',88,'Verified',4,'Good tablet and syrup supplier'),('Care Distributors','Naveen M','9876543204','care@example.com','Tumakuru','29RSTUV3456W1Z1',82,'Pending Review',4,'Use after license verification')]
            db.executemany('INSERT INTO suppliers(name,contact_person,phone,email,address,gst_no,trust_score,license_status,delivery_rating,notes) VALUES(?,?,?,?,?,?,?,?,?,?)',sups)
        if db.execute('SELECT COUNT(*) c FROM medicines').fetchone()['c']==0:
            meds=[('Dolo 650','Tablet','Micro Labs','DOL65001','2025-01-01',(today()+timedelta(days=180)).isoformat(),120,'Strip',14,22,1,'Apollo Distributors','','8901001','Safe demo stock'),('Azithromycin 500mg','Tablet','Cipla','AZI50012','2025-02-10',(today()+timedelta(days=20)).isoformat(),15,'Strip',45,70,2,'MedPlus Suppliers','','8901002','Near expiry demo'),('Pantoprazole 40mg','Tablet','Sun Pharma','PAN4023','2024-01-20',(today()-timedelta(days=20)).isoformat(),20,'Strip',20,30,3,'HealthPlus Pharma','','8901003','Expired demo'),('ORS Powder','Powder','Himalaya','ORS2026','2025-03-01',(today()+timedelta(days=240)).isoformat(),5,'Sachet',8,12,2,'MedPlus Suppliers','','8901004','Low stock demo'),('Insulin Injection','Injection','Biocon','INS1008','2025-04-05',(today()+timedelta(days=6)).isoformat(),3,'Vial',250,320,1,'Apollo Distributors','','8901005','Critical and low stock')]
            db.executemany('INSERT INTO medicines(name,category,manufacturer,batch_no,mfg_date,expiry_date,quantity,unit,purchase_price,selling_price,supplier_id,supplier,image,barcode,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',meds)
            db.execute('INSERT INTO activities(text,type) VALUES(?,?)',('System ready with sample medicines and trusted suppliers','success'))
        db.commit()

def all_medicines():
    with conn() as db: rows=db.execute('''SELECT m.*, s.name supplier_name, s.phone supplier_phone, s.email supplier_email, s.trust_score supplier_trust FROM medicines m LEFT JOIN suppliers s ON m.supplier_id=s.id ORDER BY m.expiry_date ASC''').fetchall()
    out=[]
    for r in rows:
        d=dict(r); d['status'],d['status_class'],d['days_left']=status_for(d['expiry_date'],d['quantity']); out.append(d)
    return out

def stats():
    meds=all_medicines()
    return {'total':len(meds),'low':sum(1 for m in meds if m['status']=='Low Stock' or (m['quantity']<=settings_row().get('low_stock_threshold',10) and m['days_left']>=0)),'near':sum(1 for m in meds if 0<=m['days_left']<=30),'expired':sum(1 for m in meds if m['days_left']<0),'suppliers':supplier_count(),'reorder':sum(1 for m in meds if m['quantity']<=settings_row().get('low_stock_threshold',10))}

def supplier_count():
    with conn() as db: return db.execute('SELECT COUNT(*) c FROM suppliers').fetchone()['c']

def notifications():
    ns=[]; st=settings_row()
    for m in all_medicines():
        if m['days_left']<0: ns.append({'type':'danger','title':'Expired','text':f"{m['name']} expired {abs(m['days_left'])} days ago."})
        elif m['days_left']<=st.get('alert_days_2',7): ns.append({'type':'danger','title':'7-Day Alert','text':f"{m['name']} expires in {m['days_left']} days."})
        elif m['days_left']<=st.get('alert_days_1',30): ns.append({'type':'warning','title':'30-Day Alert','text':f"{m['name']} expires in {m['days_left']} days."})
        if m['quantity']<=st.get('low_stock_threshold',10) and m['days_left']>=0: ns.append({'type':'warning','title':'Reorder Required','text':f"{m['name']} is low stock. Suggested supplier: {m.get('supplier_name') or m.get('supplier')}."})
    return ns[:30]

def send_email(to, subject, msg):
    st=settings_row(); sender=st.get('smtp_email'); pwd=st.get('smtp_password')
    if not st.get('email_enabled') or not sender or not pwd or not to: return False,'Email not configured, so this is saved as simulation.'
    try:
        with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context(),timeout=10) as server:
            server.login(sender,pwd); server.sendmail(sender,to,f'Subject: {subject}\n\n{msg}'.encode())
        return True,'Real email sent successfully.'
    except Exception as e: return False,f'Email failed: {e}'

@app.context_processor
def glob(): return {'current_user':session,'global_notifications':notifications(),'global_stats':stats(),'app_settings':settings_row()}

@app.route('/')
def index(): return render_template('index.html')
@app.route('/features')
def features(): return render_template('features.html')
@app.route('/contact',methods=['GET','POST'])
def contact():
    if request.method=='POST': flash('Message saved successfully.','success'); return redirect(url_for('contact'))
    return render_template('contact.html')
@app.route('/demo-users')
def demo_users(): return render_template('demo_users.html')
@app.route('/login')
def login_choice(): return render_template('login_choice.html')
@app.route('/login/admin',methods=['GET','POST'])
def login_admin(): return do_login('admin')
@app.route('/login/staff',methods=['GET','POST'])
def login_staff(): return do_login('staff')
def do_login(role):
    if request.method=='POST':
        email=request.form.get('email','').lower().strip(); pwd=request.form.get('password','')
        with conn() as db: u=db.execute('SELECT * FROM users WHERE email=? AND role=?',(email,role)).fetchone()
        if u and check_password_hash(u['password'],pwd):
            session.clear(); session.update({'user_id':u['id'],'name':u['name'],'email':u['email'],'role':u['role']}); flash(f'Welcome {u["name"]}!','success'); return redirect(url_for('dashboard'))
        flash('Invalid login details.','danger')
    return render_template('login.html',role=role)
@app.route('/logout')
def logout(): session.clear(); flash('Logged out successfully.','success'); return redirect(url_for('index'))
@app.route('/dashboard')
@login_required()
def dashboard():
    with conn() as db: acts=db.execute('SELECT * FROM activities ORDER BY id DESC LIMIT 8').fetchall()
    return render_template('dashboard.html',medicines=all_medicines(),stats=stats(),activities=acts,notifications=notifications())
@app.route('/add',methods=['GET','POST'])
@login_required()
def add_medicine():
    if request.method=='POST':
        d=request.form; image=''; f=request.files.get('image')
        if f and f.filename:
            image=datetime.now().strftime('%Y%m%d%H%M%S_')+secure_filename(f.filename); f.save(os.path.join(UPLOAD_FOLDER,image))
        with conn() as db:
            sup=db.execute('SELECT * FROM suppliers WHERE id=?',(d.get('supplier_id'),)).fetchone(); sname=sup['name'] if sup else d.get('supplier')
            db.execute('INSERT INTO medicines(name,category,manufacturer,batch_no,mfg_date,expiry_date,quantity,unit,purchase_price,selling_price,supplier_id,supplier,image,barcode,notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(d.get('name'),d.get('category'),d.get('manufacturer'),d.get('batch_no'),d.get('mfg_date'),d.get('expiry_date'),int(d.get('quantity') or 0),d.get('unit'),float(d.get('purchase_price') or 0),float(d.get('selling_price') or 0),int(d.get('supplier_id') or 0) or None,sname,image,d.get('barcode'),d.get('notes')))
            mid=db.execute('SELECT last_insert_rowid() id').fetchone()['id']
            db.execute('INSERT INTO purchases(medicine_id,medicine_name,supplier_id,supplier_name,quantity,purchase_price,purchase_date) VALUES(?,?,?,?,?,?,?)',(mid,d.get('name'),int(d.get('supplier_id') or 0) or None,sname,int(d.get('quantity') or 0),float(d.get('purchase_price') or 0),today().isoformat()))
            db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Added medicine {d.get('name')} from {sname}",'success')); db.commit()
        flash('Medicine added successfully.','success'); return redirect(url_for('inventory'))
    with conn() as db: suppliers=db.execute('SELECT * FROM suppliers ORDER BY trust_score DESC').fetchall()
    return render_template('add.html',suppliers=suppliers)
@app.route('/inventory')
@login_required()
def inventory(): return render_template('inventory.html',medicines=all_medicines(),stats=stats())
@app.route('/delete/<int:mid>',methods=['POST'])
@login_required('admin')
def delete_medicine(mid):
    with conn() as db:
        med=db.execute('SELECT name FROM medicines WHERE id=?',(mid,)).fetchone(); db.execute('DELETE FROM medicines WHERE id=?',(mid,)); db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Deleted medicine {med['name'] if med else mid}",'danger')); db.commit()
    flash('Medicine deleted.','success'); return redirect(url_for('inventory'))
@app.route('/dispose/<int:mid>',methods=['GET','POST'])
@login_required()
def dispose(mid):
    with conn() as db: med=db.execute('SELECT * FROM medicines WHERE id=?',(mid,)).fetchone()
    if request.method=='POST':
        qty=int(request.form.get('quantity') or 0); reason=request.form.get('reason'); ddate=request.form.get('disposal_date') or today().isoformat()
        with conn() as db:
            db.execute('INSERT INTO disposals(medicine_id,medicine_name,quantity,reason,disposal_date,disposed_by) VALUES(?,?,?,?,?,?)',(mid,med['name'],qty,reason,ddate,session.get('name'))); db.execute('UPDATE medicines SET quantity=MAX(quantity-?,0) WHERE id=?',(qty,mid)); db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Disposed {qty} units of {med['name']}",'danger')); db.commit()
        flash('Disposal recorded.','success'); return redirect(url_for('inventory'))
    return render_template('dispose.html',med=med)
@app.route('/alerts')
@login_required()
def alerts(): return render_template('alerts.html',medicines=all_medicines(),notifications=notifications())

@app.route('/supplier-intro')
def supplier_intro():
    return render_template('supplier_intro.html')

@app.route('/suppliers')
@login_required()
def suppliers():
    with conn() as db: rows=db.execute('SELECT * FROM suppliers ORDER BY trust_score DESC').fetchall()
    return render_template('suppliers.html',suppliers=rows)
@app.route('/supplier/add',methods=['GET','POST'])
@login_required('admin')
def supplier_add():
    if request.method=='POST':
        d=request.form
        with conn() as db: db.execute('INSERT INTO suppliers(name,contact_person,phone,email,address,gst_no,trust_score,license_status,delivery_rating,notes) VALUES(?,?,?,?,?,?,?,?,?,?)',(d.get('name'),d.get('contact_person'),d.get('phone'),d.get('email'),d.get('address'),d.get('gst_no'),int(d.get('trust_score') or 80),d.get('license_status'),int(d.get('delivery_rating') or 4),d.get('notes'))); db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Added supplier {d.get('name')}",'success')); db.commit()
        flash('Supplier added.','success'); return redirect(url_for('suppliers'))
    return render_template('supplier_form.html')
@app.route('/reports')
@login_required()
def reports(): return render_template('reports.html',medicines=all_medicines(),stats=stats())
@app.route('/disposals')
@login_required()
def disposals():
    with conn() as db: rows=db.execute('SELECT * FROM disposals ORDER BY id DESC').fetchall()
    return render_template('disposals.html',disposals=rows)
@app.route('/purchases')
@login_required()
def purchases():
    with conn() as db: rows=db.execute('SELECT * FROM purchases ORDER BY id DESC').fetchall()
    return render_template('purchases.html',purchases=rows)
@app.route('/activity-log')
@login_required()
def activity_log():
    with conn() as db: rows=db.execute('SELECT * FROM activities ORDER BY id DESC LIMIT 100').fetchall()
    return render_template('activity_log.html',activities=rows)

@app.route('/role-access')
@login_required()
def role_access():
    return render_template('role_access.html')

@app.route('/users', methods=['GET','POST'])
@login_required('admin')
def users():
    if request.method=='POST':
        d=request.form
        name=d.get('name','').strip()
        email=d.get('email','').lower().strip()
        password=d.get('password','').strip()
        role=d.get('role','staff')
        phone=d.get('phone','').strip()
        if not name or not email or not password or role not in ['admin','staff']:
            flash('Please fill all user details correctly.','danger')
            return redirect(url_for('users'))
        try:
            with conn() as db:
                db.execute('INSERT INTO users(name,email,password,role,phone) VALUES(?,?,?,?,?)',(name,email,generate_password_hash(password),role,phone))
                db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Created new {role} user: {name}",'success'))
                db.commit()
            flash(f'{role.title()} account created successfully.','success')
        except sqlite3.IntegrityError:
            flash('This email already exists. Use another email.','danger')
        return redirect(url_for('users'))
    with conn() as db:
        rows=db.execute('SELECT id,name,email,role,phone,created_at FROM users ORDER BY role,name').fetchall()
    return render_template('users.html',users=rows)

@app.route('/users/delete/<int:uid>', methods=['POST'])
@login_required('admin')
def user_delete(uid):
    if uid==session.get('user_id'):
        flash('You cannot delete your own logged-in account.','warning')
        return redirect(url_for('users'))
    with conn() as db:
        u=db.execute('SELECT name,role FROM users WHERE id=?',(uid,)).fetchone()
        db.execute('DELETE FROM users WHERE id=?',(uid,))
        if u:
            db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f"Deleted {u['role']} user: {u['name']}",'danger'))
        db.commit()
    flash('User removed.','success')
    return redirect(url_for('users'))

@app.route('/settings',methods=['GET','POST'])
@login_required()
def settings():
    if request.method=='POST':
        d=request.form
        with conn() as db:
            db.execute('UPDATE users SET name=?,phone=? WHERE id=?',(d.get('display_name'),d.get('user_phone'),session.get('user_id'))); session['name']=d.get('display_name') or session.get('name')
            db.execute('UPDATE app_settings SET alert_email=?,alert_phone=?,smtp_email=?,smtp_password=?,email_enabled=?,sms_enabled=?,low_stock_threshold=?,alert_days_1=?,alert_days_2=? WHERE id=1',(d.get('alert_email'),d.get('alert_phone'),d.get('smtp_email'),d.get('smtp_password'),1 if d.get('email_enabled') else 0,1 if d.get('sms_enabled') else 0,int(d.get('low_stock_threshold') or 10),int(d.get('alert_days_1') or 30),int(d.get('alert_days_2') or 7))); db.execute('INSERT INTO activities(text,type) VALUES(?,?)',('Updated alert settings','info')); db.commit()
        flash('Settings saved.','success'); return redirect(url_for('settings'))
    with conn() as db: user=db.execute('SELECT * FROM users WHERE id=?',(session.get('user_id'),)).fetchone()
    return render_template('settings.html',settings=settings_row(),user=user)
@app.route('/send-test-alert',methods=['POST'])
@login_required()
def send_test_alert():
    st=settings_row(); ok,msg=send_email(st.get('alert_email'),'MediTrack Test Alert','This is a test alert from MediTrack.')
    with conn() as db: db.execute('INSERT INTO activities(text,type) VALUES(?,?)',(f'Test alert: {msg}','success' if ok else 'warning')); db.commit()
    flash(msg,'success' if ok else 'warning'); return redirect(url_for('settings'))
@app.route('/export/csv')
@login_required()
def export_csv():
    out=io.StringIO(); w=csv.writer(out); w.writerow(['Name','Category','Batch','Expiry','Qty','Status','Supplier'])
    for m in all_medicines(): w.writerow([m['name'],m['category'],m['batch_no'],m['expiry_date'],m['quantity'],m['status'],m.get('supplier_name') or m.get('supplier')])
    return send_file(io.BytesIO(out.getvalue().encode()),mimetype='text/csv',as_attachment=True,download_name='meditrack_report.csv')
@app.route('/api/chart-data')
@login_required()
def chart_data():
    cats={}; cat_meds={}; med_qty={}; status={'Safe':0,'Low Stock':0,'Near Expiry':0,'Critical':0,'Expired':0}; months={}
    status_meds={}; month_meds={}; medicine_details={}
    for m in all_medicines():
        cats[m['category']]=cats.get(m['category'],0)+1
        cat_meds.setdefault(m['category'],[]).append(m['name'])
        med_qty[m['name']]=int(m['quantity'] or 0)
        status[m['status']]=status.get(m['status'],0)+1
        status_meds.setdefault(m['status'],[]).append(m['name'])
        month=m['expiry_date'][:7]
        months[month]=months.get(month,0)+1
        month_meds.setdefault(month,[]).append(m['name'])
        medicine_details[m['name']]={'category':m['category'],'supplier':m.get('supplier_name') or m.get('supplier') or 'Not assigned','status':m['status'],'batch':m['batch_no']}
    return jsonify({'categories':cats,'category_medicines':cat_meds,'medicine_qty':med_qty,'statuses':status,'status_medicines':status_meds,'months':months,'month_medicines':month_meds,'medicine_details':medicine_details})
if __name__=='__main__': init_db(); app.run(debug=True)
