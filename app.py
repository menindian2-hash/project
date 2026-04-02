import os
from flask import Flask

# Force Flask to look for templates in the current project folder
app = Flask(__name__, template_folder=os.path.join(os.getcwd(), "templates"))
print("TEMPLATE FOLDER:", app.template_folder)

from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

import os
app = Flask(__name__, template_folder=os.path.join(os.getcwd(), "templates"))
print("Templates loaded from:", app.template_folder)
app.secret_key = 'roomsync_secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///roomsync.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


# --------------------------- MODELS ---------------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    gender = db.Column(db.String(20))
    sleep_time = db.Column(db.String(50))
    cleanliness = db.Column(db.String(50))
    budget = db.Column(db.Integer)
    food_pref = db.Column(db.String(50))
    study_time = db.Column(db.String(50))
    age_group = db.Column(db.String(50))
    profession = db.Column(db.String(50))
    smoking_drinking = db.Column(db.String(10))


class RoomGroup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150))
    # store user ids as comma separated string: "1,2,3"
    members = db.Column(db.String(300))


class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey('room_group.id'), nullable=False)
    description = db.Column(db.String(200))
    amount = db.Column(db.Float)
    paid_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    involved_users = db.Column(db.String(200))
    date = db.Column(db.DateTime, default=datetime.utcnow)

    paid_by_user = db.relationship("User", foreign_keys=[paid_by])



# --------------------------- ROUTES ---------------------------

@app.route('/')
def home():
    return render_template('home.html')


# ---------- REGISTER ----------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        # collect fields from form (ensure your register.html uses same names)
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        gender = request.form.get('gender', '')
        sleep_time = request.form.get('sleep_time', '')
        cleanliness = request.form.get('cleanliness', '')
        budget = request.form.get('budget', 0)
        food_pref = request.form.get('food_pref', '')
        study_time = request.form.get('study_time', '')
        age_group = request.form.get('age_group', '')
        profession = request.form.get('profession', '')
        smoking_drinking = request.form.get('smoking_drinking', '')

        # basic duplicate check
        existing = User.query.filter_by(email=email).first()
        if existing:
            flash('Email already registered. Login or use different email.', 'danger')
            return redirect('/register')

        new_user = User(
            name=name, email=email, password=password,
            gender=gender, sleep_time=sleep_time, cleanliness=cleanliness,
            budget=budget, food_pref=food_pref, study_time=study_time,
            age_group=age_group, profession=profession, smoking_drinking=smoking_drinking
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect('/login')
    return render_template('register.html')


# ---------- LOGIN ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email, password=password).first()
        if user:
            session['user_email'] = user.email
            session['user_id'] = user.id
            flash('Login successful.', 'success')
            return redirect('/dashboard')
        flash('Invalid credentials.', 'danger')
    return render_template('login.html')


# ---------- DASHBOARD ----------
@app.route('/dashboard')
def dashboard():
    if 'user_email' not in session:
        return redirect('/login')
    user = User.query.filter_by(email=session['user_email']).first()
    # show groups user belongs to
    groups = []
    all_groups = RoomGroup.query.all()
    for g in all_groups:
        member_ids = [int(x) for x in g.members.split(',')] if g.members else []
        if user.id in member_ids:
            groups.append(g)
    return render_template('dashboard.html', user=user, groups=groups)


# ---------- CREATE GROUP ----------
@app.route('/create_group', methods=['GET', 'POST'])
def create_group():
    if 'user_email' not in session:
        return redirect('/login')
    if request.method == 'POST':
        name = request.form['group_name'].strip()
        # create group with current user as first member
        user_id = session.get('user_id')
        members = str(user_id)
        group = RoomGroup(name=name, members=members)
        db.session.add(group)
        db.session.commit()
        flash(f'Group "{name}" created. Share Group ID: {group.id} to invite members.', 'success')
        return redirect('/dashboard')
    return render_template('create_group.html')


# ---------- JOIN GROUP ----------
@app.route('/join_group', methods=['GET', 'POST'])
def join_group():
    if 'user_email' not in session:
        return redirect('/login')
    if request.method == 'POST':
        gid = request.form['group_id']
        group = RoomGroup.query.filter_by(id=gid).first()
        if not group:
            flash('Group not found.', 'danger')
            return redirect('/join_group')
        member_ids = group.members.split(',') if group.members else []
        uid = str(session.get('user_id'))
        if uid in member_ids:
            flash('You are already a member of this group.', 'info')
            return redirect('/dashboard')
        member_ids.append(uid)
        group.members = ",".join(member_ids)
        db.session.commit()
        flash(f'Joined group "{group.name}" successfully.', 'success')
        return redirect('/dashboard')
    return render_template('join_group.html')


# ---------- ADD EXPENSE ----------
@app.route('/add_expense/<int:group_id>', methods=['GET', 'POST'])
def add_expense(group_id):
    if 'user_email' not in session:
        return redirect('/login')
    group = RoomGroup.query.get_or_404(group_id)
    # prepare member user objects
    member_id = [int(x) for x in group.members.split(',')] if group.members else []
    members = [User.query.get(m) for m in member_id]

    if request.method == 'POST':
        description = request.form['description']
        amount = float(request.form['amount'])
        paid_by = int(request.form['paid_by'])
        involved_users = request.form.getlist('involved_users')  # list of ids as strings
        if not involved_users:
            flash('Select at least one participant for the expense.', 'danger')
            return redirect(url_for('add_expense', group_id=group_id))
        involved_str = ",".join(involved_users)
        exp = Expense(group_id=group.id, description=description, amount=amount,
                      paid_by=paid_by, involved_users=involved_str)
        db.session.add(exp)
        db.session.commit()
        flash('Expense added successfully.', 'success')
        return redirect(url_for('view_expenses', group_id=group_id))

    return render_template('add_expense.html', group=group, members=members)


# ---------- VIEW EXPENSES ----------
@app.route('/view_expenses/<int:group_id>')
def view_expenses(group_id):
    if "user_email" not in session:
        return redirect('/login')

    group = RoomGroup.query.get_or_404(group_id)
    expenses = Expense.query.filter_by(group_id=group_id).all()

    for exp in expenses:
        ids = [int(x) for x in exp.involved_users.split(",")]
        exp.participants = User.query.filter(User.id.in_(ids)).all()

    return render_template("view_expenses.html", group=group, expenses=expenses)



# ---------- EXPENSE SUMMARY (group total and per-user balance simple) ----------
@app.route('/expense_summary/<int:group_id>')
def expense_summary(group_id):
    if 'user_email' not in session:
        return redirect('/login')
    group = RoomGroup.query.get_or_404(group_id)
    member_ids = [int(x) for x in group.members.split(',')] if group.members else []
    members = [User.query.get(m) for m in member_ids]

    # compute simple balances: how much each member paid and owes
    balances = {m.id: 0.0 for m in members}  # positive means this user is owed money
    expenses = Expense.query.filter_by(group_id=group_id).all()
    for e in expenses:
        involved = [int(x) for x in e.involved_users.split(',')] if e.involved_users else []
        if not involved:
            continue
        share = e.amount / len(involved)
        # payer gets +amount (they paid total), then others owe share
        balances[e.paid_by] += e.amount
        for uid in involved:
            balances[uid] -= share

    # prepare display: name and final balance (positive => they should receive money)
    summary = []
    for u in members:
        summary.append({
            'name': u.name,
            'balance': round(balances.get(u.id, 0.0), 2)
        })

    return render_template('expense_summary.html', group=group, summary=summary)


# ---------- LOGOUT ----------
@app.route('/logout')
def logout():
    session.pop('user_email', None)
    session.pop('user_id', None)
    flash('Logged out.', 'info')
    return redirect('/')

# ---------- FIND ROOMMATE ----------
@app.route('/find_roommate')
def find_roommate():
    if 'user_email' not in session:
        return redirect('/login')

    current_user = User.query.filter_by(email=session['user_email']).first()
    all_users = User.query.all()
    matches = []

    for u in all_users:
        if u.id == current_user.id:
            continue
        score = 0
        if u.gender == current_user.gender: score += 10
        if u.sleep_time == current_user.sleep_time: score += 15
        if u.cleanliness == current_user.cleanliness: score += 15
        if abs(int(u.budget) - int(current_user.budget)) <= 2000: score += 10
        if u.food_pref == current_user.food_pref: score += 10
        if u.study_time == current_user.study_time: score += 10
        if u.age_group == current_user.age_group: score += 15
        if u.profession == current_user.profession: score += 10
        if u.smoking_drinking == current_user.smoking_drinking: score += 5

        matches.append({
            'name': u.name,
            'email': u.email,
            'budget': u.budget,
            'score': score
        })

    matches.sort(key=lambda x: x['score'], reverse=True)
    return render_template('find_roommate.html', matches=matches)


# ---------- RUN ----------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
