from flask import Flask, render_template, request, redirect, url_for, flash, abort
from extensions import db
from email_sender import send_email
from models import User, Campaign, TrackingLink, ClickLog
from tracking import generate_unique_link, process_click
import csv
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'boom'  # измени на случайную строку
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///phishing.db'
db.init_app(app)

# ------------------- Маршруты -------------------

@app.route('/')
def index():
    """Главная страница со списком кампаний."""
    campaigns = Campaign.query.all()
    return render_template('index.html', campaigns=campaigns)

@app.route('/campaign/new', methods=['GET', 'POST'])
def new_campaign():
    """Создание новой фишинговой кампании."""
    if request.method == 'POST':
        name = request.form['name']
        subject = request.form['subject']
        template_html = request.form['template_html']
        campaign = Campaign(name=name, subject=subject, template_html=template_html)
        db.session.add(campaign)
        db.session.commit()
        flash('Кампания успешно создана')
        return redirect(url_for('index'))
    return render_template('campaign_form.html')

@app.route('/campaign/<int:id>/send', methods=['POST'])
def send_campaign(id):
    """Отправка писем всем пользователям по кампании."""
    campaign = Campaign.query.get_or_404(id)
    users = User.query.all()  # можно добавить фильтр по отделу
    for user in users:
        link = generate_unique_link(user.id, campaign.id)
        # Заменяем плейсхолдер {{link}} в HTML-шаблоне на реальную ссылку
        html_body = campaign.template_html.replace('{{link}}', link)
        # Здесь должна быть отправка письма (вызов функции из email_sender)
        # Пока закомментируем, так как email_sender ещё не реализован
        # send_email(user.email, campaign.subject, html_body)
        send_email(user.email, campaign.subject, html_body)
    campaign.status = 'sent'
    db.session.commit()
    flash('Письма отправлены (в режиме отладки)')
    return redirect(url_for('index'))

@app.route('/campaign/<int:id>/stats')
def campaign_stats(id):
    """Просмотр статистики по кампании."""
    campaign = Campaign.query.get_or_404(id)
    links = TrackingLink.query.filter_by(campaign_id=id).all()
    total_sent = len(links)
    total_clicks = sum(link.click_count for link in links)
    unique_clicks = sum(1 for link in links if link.clicked)
    # Детальная информация по каждому пользователю
    stats = []
    for link in links:
        user = User.query.get(link.user_id)
        stats.append({
            'user': user.name if user else 'Unknown',
            'email': user.email if user else 'Unknown',
            'clicked': link.clicked,
            'click_count': link.click_count,
            'first_click': link.first_click_at,
            'ip': link.ip_address,
            'user_agent': link.user_agent
        })
    return render_template('stats.html', campaign=campaign, total_sent=total_sent,
                          total_clicks=total_clicks, unique_clicks=unique_clicks,
                          stats=stats)

@app.route('/users/import', methods=['GET', 'POST'])
def import_users():
    """Импорт пользователей из CSV-файла (формат: имя,email,отдел)."""
    if request.method == 'POST':
        file = request.files['file']
        if not file:
            flash('Файл не выбран')
            return redirect(request.url)
        stream = file.read().decode('utf-8').splitlines()
        reader = csv.reader(stream)
        imported = 0
        for row in reader:
            if len(row) < 2:
                continue  # пропускаем некорректные строки
            name = row[0].strip()
            email = row[1].strip()
            department = row[2].strip() if len(row) > 2 else ''
            if not User.query.filter_by(email=email).first():
                user = User(name=name, email=email, department=department)
                db.session.add(user)
                imported += 1
        db.session.commit()
        flash(f'Импортировано пользователей: {imported}')
        return redirect(url_for('index'))
    return render_template('import_users.html')

@app.route('/click/<token>')
def track_click(token):
    """Обработка перехода по уникальной ссылке."""
    # Вызываем функцию из tracking.py для логирования клика
    success = process_click(token, request.remote_addr, request.headers.get('User-Agent'))
    if not success:
        abort(404)
    # Перенаправляем на страницу-предупреждение (или можно на другой сайт)
    return render_template('phished.html')

# ------------------- Запуск -------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)