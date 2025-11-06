from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import enum

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///hostel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Define enums and models
class UserRole(enum.Enum):
    STUDENT = "student"
    ADMIN = "admin"

class BookingStatus(enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"

class RoomType(enum.Enum):
    SINGLE = "single"
    DOUBLE = "double"
    TRIPLE = "triple"
    QUAD = "quad"

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    student_id = db.Column(db.String(20), unique=True, nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    role = db.Column(db.Enum(UserRole), default=UserRole.STUDENT)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == UserRole.ADMIN

class Hostel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    amenities = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hostel_id = db.Column(db.Integer, db.ForeignKey('hostel.id'), nullable=False)
    room_number = db.Column(db.String(10), nullable=False)
    room_type = db.Column(db.Enum(RoomType), nullable=False)
    floor = db.Column(db.Integer, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    price_per_semester = db.Column(db.Float, nullable=False)
    is_available = db.Column(db.Boolean, default=True)
    features = db.Column(db.Text)

    hostel = db.relationship('Hostel', backref=db.backref('rooms', lazy=True))

    def get_available_beds(self):
        # Use filter() instead of filter_by() for complex conditions
        booked_beds = Booking.query.filter(
            Booking.room_id == self.id,
            Booking.status.in_([BookingStatus.PENDING, BookingStatus.APPROVED])
        ).count()
        return self.capacity - booked_beds

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    hostel_id = db.Column(db.Integer, db.ForeignKey('hostel.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.utcnow)
    check_in_date = db.Column(db.Date, nullable=False)
    check_out_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.Enum(BookingStatus), default=BookingStatus.PENDING)
    special_requests = db.Column(db.Text)
    
    user = db.relationship('User', backref=db.backref('bookings', lazy=True))
    hostel = db.relationship('Hostel', backref=db.backref('bookings', lazy=True))
    room = db.relationship('Room', backref=db.backref('bookings', lazy=True))

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    hostel_id = db.Column(db.Integer, db.ForeignKey('hostel.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_approved = db.Column(db.Boolean, default=False)

    user = db.relationship('User', backref=db.backref('reviews', lazy=True))
    hostel = db.relationship('Hostel', backref=db.backref('reviews', lazy=True))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Admin required decorator
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('Admin access required!', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
def index():
    hostels = Hostel.query.filter_by(is_active=True).all()
    for hostel in hostels:
        reviews = Review.query.filter_by(hostel_id=hostel.id, is_approved=True).all()
        if reviews:
            hostel.avg_rating = sum(review.rating for review in reviews) / len(reviews)
        else:
            hostel.avg_rating = 0
    return render_template('index.html', hostels=hostels)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        student_id = request.form['student_id']
        phone = request.form['phone']
        password = request.form['password']
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists!', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered!', 'error')
            return redirect(url_for('register'))
            
        user = User(username=username, email=email, student_id=student_id, phone=phone)
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            flash('Login successful!', 'success')
            if user.is_admin():
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password!', 'error')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.booking_date.desc()).all()
    return render_template('dashboard.html', bookings=user_bookings)

@app.route('/hostel/<int:hostel_id>')
@login_required
def hostel_detail(hostel_id):
    hostel = Hostel.query.get_or_404(hostel_id)
    rooms = Room.query.filter_by(hostel_id=hostel_id, is_available=True).all()
    
    # Calculate available beds for each room
    for room in rooms:
        room.available_beds = room.get_available_beds()
    
    # Get approved reviews
    reviews = Review.query.filter_by(hostel_id=hostel_id, is_approved=True).order_by(Review.created_at.desc()).all()
    
    # Calculate average rating
    if reviews:
        avg_rating = sum(review.rating for review in reviews) / len(reviews)
    else:
        avg_rating = 0
    
    return render_template('book_hostel.html', 
                         hostel=hostel, 
                         rooms=rooms, 
                         reviews=reviews, 
                         avg_rating=avg_rating,
                         RoomType=RoomType)

@app.route('/book/<int:hostel_id>/<int:room_id>', methods=['GET', 'POST'])
@login_required
def book_room(hostel_id, room_id):
    hostel = Hostel.query.get_or_404(hostel_id)
    room = Room.query.get_or_404(room_id)
    
    if request.method == 'POST':
        check_in_date = datetime.strptime(request.form['check_in_date'], '%Y-%m-%d').date()
        check_out_date = datetime.strptime(request.form['check_out_date'], '%Y-%m-%d').date()
        special_requests = request.form.get('special_requests', '')
        
        # Check if room has available beds
        if room.get_available_beds() <= 0:
            flash('Sorry, no available beds in this room!', 'error')
            return redirect(url_for('hostel_detail', hostel_id=hostel_id))
        
        # Check for existing booking for same period - use filter() instead of filter_by()
        existing_booking = Booking.query.filter(
            Booking.user_id == current_user.id,
            Booking.room_id == room_id,
            Booking.status.in_([BookingStatus.PENDING, BookingStatus.APPROVED])
        ).first()
        
        if existing_booking:
            flash('You already have a booking for this room!', 'error')
            return redirect(url_for('hostel_detail', hostel_id=hostel_id))
        
        # Create booking
        booking = Booking(
            user_id=current_user.id,
            hostel_id=hostel_id,
            room_id=room_id,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            special_requests=special_requests,
            status=BookingStatus.PENDING
        )
        
        db.session.add(booking)
        db.session.commit()
        
        flash('Booking request submitted! Waiting for admin approval.', 'success')
        return redirect(url_for('booking_success', booking_id=booking.id))
    
    return render_template('book_room.html', hostel=hostel, room=room)

@app.route('/booking/success/<int:booking_id>')
@login_required
def booking_success(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.user_id != current_user.id and not current_user.is_admin():
        flash('Access denied!', 'error')
        return redirect(url_for('index'))
    return render_template('booking_success.html', booking=booking)

@app.route('/my-bookings')
@login_required
def my_bookings():
    bookings = Booking.query.filter_by(user_id=current_user.id).order_by(Booking.booking_date.desc()).all()
    return render_template('my_bookings.html', bookings=bookings)

@app.route('/cancel-booking/<int:booking_id>')
@login_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    
    if booking.user_id != current_user.id:
        flash('You can only cancel your own bookings!', 'error')
        return redirect(url_for('my_bookings'))
    
    booking.status = BookingStatus.CANCELLED
    db.session.commit()
    
    flash('Booking cancelled successfully!', 'success')
    return redirect(url_for('my_bookings'))

# Review System
@app.route('/review/<int:hostel_id>', methods=['GET', 'POST'])
@login_required
def add_review(hostel_id):
    hostel = Hostel.query.get_or_404(hostel_id)
    
    # Check if user has stayed at this hostel
    has_booking = Booking.query.filter_by(
        user_id=current_user.id, 
        hostel_id=hostel_id,
        status=BookingStatus.APPROVED
    ).first()
    
    if not has_booking and not current_user.is_admin():
        flash('You can only review hostels you have stayed at!', 'error')
        return redirect(url_for('hostel_detail', hostel_id=hostel_id))
    
    if request.method == 'POST':
        rating = int(request.form['rating'])
        comment = request.form['comment']
        
        review = Review(
            user_id=current_user.id,
            hostel_id=hostel_id,
            rating=rating,
            comment=comment,
            is_approved=current_user.is_admin()  # Auto-approve admin reviews
        )
        
        db.session.add(review)
        db.session.commit()
        
        flash('Review submitted! ' + ('Published.' if current_user.is_admin() else 'Waiting for approval.'), 'success')
        return redirect(url_for('hostel_detail', hostel_id=hostel_id))
    
    return render_template('add_review.html', hostel=hostel)

# Admin Routes
@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    stats = {
        'total_hostels': Hostel.query.count(),
        'total_rooms': Room.query.count(),
        'total_bookings': Booking.query.count(),
        'pending_bookings': Booking.query.filter_by(status=BookingStatus.PENDING).count(),
        'pending_reviews': Review.query.filter_by(is_approved=False).count(),
        'total_users': User.query.count()
    }
    
    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(10).all()
    return render_template('admin/dashboard.html', stats=stats, recent_bookings=recent_bookings)

@app.route('/admin/hostels')
@login_required
@admin_required
def admin_hostels():
    hostels = Hostel.query.all()
    return render_template('admin/hostels.html', hostels=hostels)

@app.route('/admin/hostels/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_hostel():
    if request.method == 'POST':
        name = request.form['name']
        location = request.form['location']
        description = request.form['description']
        amenities = request.form['amenities']
        
        hostel = Hostel(
            name=name,
            location=location,
            description=description,
            amenities=amenities
        )
        
        db.session.add(hostel)
        db.session.commit()
        
        flash('Hostel added successfully!', 'success')
        return redirect(url_for('admin_hostels'))
    
    return render_template('admin/add_hostel.html')

@app.route('/admin/rooms')
@login_required
@admin_required
def admin_rooms():
    rooms = Room.query.all()
    return render_template('admin/rooms.html', rooms=rooms)

@app.route('/admin/rooms/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_room():
    if request.method == 'POST':
        hostel_id = request.form['hostel_id']
        room_number = request.form['room_number']
        room_type = RoomType(request.form['room_type'])
        floor = int(request.form['floor'])
        capacity = int(request.form['capacity'])
        price = float(request.form['price'])
        features = request.form['features']
        
        room = Room(
            hostel_id=hostel_id,
            room_number=room_number,
            room_type=room_type,
            floor=floor,
            capacity=capacity,
            price_per_semester=price,
            features=features
        )
        
        db.session.add(room)
        db.session.commit()
        
        flash('Room added successfully!', 'success')
        return redirect(url_for('admin_rooms'))
    
    hostels = Hostel.query.all()
    return render_template('admin/add_room.html', hostels=hostels, RoomType=RoomType)

@app.route('/admin/bookings')
@login_required
@admin_required
def admin_bookings():
    status_filter = request.args.get('status', 'all')
    
    if status_filter == 'all':
        bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    else:
        bookings = Booking.query.filter_by(status=BookingStatus[status_filter.upper()]).order_by(Booking.booking_date.desc()).all()
    
    return render_template('admin/bookings.html', bookings=bookings, BookingStatus=BookingStatus)

@app.route('/admin/booking/<int:booking_id>/<action>')
@login_required
@admin_required
def manage_booking(booking_id, action):
    booking = Booking.query.get_or_404(booking_id)
    
    if action == 'approve':
        booking.status = BookingStatus.APPROVED
        flash('Booking approved!', 'success')
    elif action == 'reject':
        booking.status = BookingStatus.REJECTED
        flash('Booking rejected!', 'success')
    
    db.session.commit()
    return redirect(url_for('admin_bookings'))

@app.route('/admin/reviews')
@login_required
@admin_required
def admin_reviews():
    reviews = Review.query.order_by(Review.created_at.desc()).all()
    return render_template('admin/reviews.html', reviews=reviews)

@app.route('/admin/review/<int:review_id>/<action>')
@login_required
@admin_required
def manage_review(review_id, action):
    review = Review.query.get_or_404(review_id)
    
    if action == 'approve':
        review.is_approved = True
        flash('Review approved!', 'success')
    elif action == 'reject':
        db.session.delete(review)
        flash('Review rejected and deleted!', 'success')
    
    db.session.commit()
    return redirect(url_for('admin_reviews'))

@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

# API endpoints
@app.route('/api/rooms/<int:hostel_id>')
def api_rooms(hostel_id):
    rooms = Room.query.filter_by(hostel_id=hostel_id, is_available=True).all()
    rooms_data = []
    for room in rooms:
        rooms_data.append({
            'id': room.id,
            'room_number': room.room_number,
            'room_type': room.room_type.value,
            'floor': room.floor,
            'capacity': room.capacity,
            'available_beds': room.get_available_beds(),
            'price': room.price_per_semester,
            'features': room.features
        })
    return jsonify(rooms_data)

def init_db():
    with app.app_context():
        try:
            # Drop all tables and recreate (for development only)
            db.drop_all()
            db.create_all()
            print("Database tables created successfully!")
            
            # Create admin user
            admin = User(
                username='admin',
                email='admin@college.edu',
                student_id='ADMIN001',
                phone='0000000000',
                role=UserRole.ADMIN
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            # Add sample hostels
            sample_hostels = [
                Hostel(
                    name='University Boys Hostel A',
                    location='Campus Zone 1',
                    description='Comfortable accommodation with all basic amenities',
                    amenities='WiFi, Laundry, Study Room, Cafeteria, Security'
                ),
                Hostel(
                    name='University Girls Hostel B', 
                    location='Campus Zone 2',
                    description='Safe and secure accommodation for female students',
                    amenities='WiFi, Security, Common Room, Gym, CCTV'
                )
            ]
            
            for hostel in sample_hostels:
                db.session.add(hostel)
            
            db.session.commit()
            
            # Add sample rooms
            hostels = Hostel.query.all()
            for hostel in hostels:
                for i in range(1, 6):
                    room = Room(
                        hostel_id=hostel.id,
                        room_number=f"{hostel.id}0{i}",
                        room_type=RoomType.DOUBLE if i % 2 == 0 else RoomType.SINGLE,
                        floor=1 if i <= 3 else 2,
                        capacity=2 if i % 2 == 0 else 1,
                        price_per_semester=45000 if i % 2 == 0 else 60000,
                        features='AC, Attached Bathroom' if i % 3 == 0 else 'Non-AC, Common Bathroom'
                    )
                    db.session.add(room)
            
            db.session.commit()
            print("Sample data added successfully!")
            
        except Exception as e:
            print(f"Error initializing database: {e}")
            db.session.rollback()

if __name__ == '__main__':
    # Clean up old database file
    if os.path.exists('hostel.db'):
        os.remove('hostel.db')
        print("Old database removed.")
    
    init_db()
    app.run(debug=True)