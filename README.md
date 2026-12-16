# 📍 R-servation – Smart Booking & Recommendation Platform

A web-based **place discovery and reservation platform** developed with Django, featuring an intelligent hybrid recommendation engine.

R-servation helps users discover interesting places, explore similar destinations, and book available time slots through an interactive reservation system.

The platform integrates **Machine Learning, recommendation algorithms, geolocation-based filtering, and web development** to deliver personalized and relevant discovery experiences.

## 🎯 Project Overview

The main goal of R-servation is to improve the way users discover and reserve places by combining personalized recommendations with real-time availability information.

Unlike traditional booking platforms, R-servation integrates a hybrid recommendation system that combines user preferences, historical interactions, place popularity, content similarity, collaborative filtering, and geographical proximity.

The recommendation engine is designed to provide relevant suggestions for both new and returning users.

## ✨ Key Features

### 🔎 1. Place Discovery
- Explore available places.
- Discover places based on user preferences.
- View similar places.
- Access personalized recommendations.
- Discover relevant destinations based on geographical proximity.
- Display places with available booking slots.

### 📅 2. Reservation Management
- Browse available booking slots.
- Reserve available time slots.
- Manage reservation-related interactions.
- Use booking information as an input to the recommendation engine.

### 🤖 3. Hybrid Recommendation System

One of the core features of R-servation is its hybrid recommendation engine.

The system combines multiple recommendation techniques to improve personalization and recommendation relevance.

**Implemented approaches:**

| Technique | Purpose |
|---|---|
| Bayesian Popularity | Rank places using popularity and rating information |
| TF-IDF | Represent place content and user preferences |
| Cosine Similarity | Measure similarity between content profiles |
| Item-Item kNN | Identify similar places based on collaborative interactions |
| TruncatedSVD | Discover latent patterns in user-place interactions |
| Haversine Distance | Calculate geographical distances between users and places |

### 🧠 4. Personalized Recommendations

The recommendation engine combines:

- User ratings and confirmed reservations.
- Sparse user-item interaction matrices.
- Content-based recommendation.
- Collaborative filtering.
- Popularity-based ranking.
- Geographical proximity when GPS coordinates are available.

**Cold-start handling:**

New users receive recommendations based on content and popularity, even when no interaction history is available.

**Availability-aware recommendations:**

Recommendations are filtered to include only places with at least one available booking slot within the next seven days.

**Explainable recommendations:**

The system returns recommendation reasons alongside results, allowing the interface to explain why a place is recommended.

### 📊 5. Recommendation Evaluation

The project includes a reproducible evaluation framework to compare different recommendation approaches.

Implemented evaluation metrics:

| Metric | Purpose |
|---|---|
| Precision@K | Measures recommendation relevance |
| Recall@K | Measures relevant items retrieved |
| NDCG@K | Evaluates ranking quality |
| MAP@K | Measures average precision |
| Catalog Coverage | Measures recommendation diversity across the catalog |
| Diversity | Evaluates variety in recommendations |
| RMSE | Measures prediction error |
| MAE | Measures average absolute prediction error |

The evaluation process uses a temporal split, reserving the last interaction of users with at least two events for testing.

Results are also analyzed according to user activity levels:

- 0–2 interactions
- 3–10 interactions
- More than 10 interactions

### 📈 6. Recommendation Optimization

- Compare popularity-based, content-based, collaborative, and hybrid approaches.
- Perform grid search on recommendation weights.
- Analyze performance trade-offs.
- Export evaluation reports and optimization results.

### 📊 7. Interaction Tracking & Analytics

- Track recommendation impressions.
- Record user clicks.
- Calculate Click-Through Rate (CTR).
- Monitor recommendation interactions through Django Admin.

## 🛠️ Technologies & Tools

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Django | Backend web framework |
| Django ORM | Database operations |
| Scikit-learn | Machine Learning algorithms |
| Pandas | Data manipulation and analysis |
| NumPy | Numerical computing |
| SciPy | Sparse matrices and scientific computing |
| TF-IDF | Content representation |
| Cosine Similarity | Content similarity calculation |
| k-Nearest Neighbors | Collaborative filtering |
| TruncatedSVD | Latent factor modeling |
| Haversine Formula | Geographical distance calculation |
| HTML / CSS / JavaScript | Frontend development |
| Git & GitHub | Version control |

## 🏗️ Recommendation System Architecture

The recommendation engine follows a hybrid architecture combining content-based and collaborative filtering techniques.

### Recommendation Workflow

```text
             USER INTERACTIONS
                     |
          +----------+----------+
          |                     |
       Ratings             Reservations
          |                     |
          +----------+----------+
                     |
             INTERACTION MATRIX
                     |
          +----------+----------+
          |          |          |
       Content   Collaborative  Popularity
       Filtering   Filtering    Ranking
          |          |          |
       TF-IDF     Item-kNN     Bayesian
          |       TruncatedSVD  Popularity
          |          |          |
          +----------+----------+
                     |
              HYBRID SCORING
                     |
             GEOGRAPHICAL FILTER
                 (Optional)
                     |
             AVAILABILITY FILTER
                     |
           PERSONALIZED TOP-K
                     |
          EXPLANATION & RESULTS
                     |
               DJANGO API
                     |
               USER INTERFACE
```

## 📂 Project Structure

```text
R-servation/
│
├── recommendations/
│   ├── artifacts/
│   ├── reports/
│   ├── ...
│   └── recommendation engine
│
├── places/
│   └── place management
│
├── requirements.txt
├── manage.py
└── README.md
```

## ⚙️ Installation & Setup

### Prerequisites

- Python 3.x
- pip
- Git

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/R-servation.git
cd R-servation
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Apply database migrations

```bash
python manage.py migrate
```

### 4. Generate demonstration data

```bash
python manage.py seed_recommendation_data
```

The demonstration dataset is generated using a fixed random seed and includes approximately:

- 200 users.
- 60 places around Greater Tunis.
- Latent user preferences.
- User ratings.
- Booking interactions.

Each user receives between 3 and 25 interactions.

To reset and regenerate only the synthetic recommendation data:

```bash
python manage.py seed_recommendation_data --reset
```

### 5. Train the recommendation engine

```bash
python manage.py train_recommender
```

The trained model artifact is saved in:

`recommendations/artifacts/`

The recommendation engine loads the artifact lazily and keeps it cached.

If the artifact is unavailable, the API falls back to popularity-based recommendations and geographical proximity when coordinates are provided.

### 6. Run the application

```bash
python manage.py runserver
```

The application will be available at:

`http://127.0.0.1:8000/`

## 🔌 Recommendation API

The application exposes the following recommendation endpoints:

### Personalized Recommendations

```http
GET /recommendations/api/?lat=36.8&lng=10.2&k=10
```

Returns personalized recommendations based on user interactions, location, and available booking slots.

GPS parameters are optional but must be provided together.

### Similar Places

```http
GET /recommendations/api/similar/{place_id}/?k=4
```

Returns places similar to a selected destination.

### Recommendation Click Tracking

```http
POST /recommendations/api/click/
```

Records user interactions with recommended places using `place_id` and `position` in a JSON request body.

Django CSRF protection remains enabled.

## 📊 Model Evaluation & Experiments

The project includes a dedicated evaluation command:

```bash
python manage.py evaluate_recommender --k 10
```

The evaluation compares:

- Popularity-based recommendations.
- Content-based recommendations.
- Collaborative filtering.
- Hybrid recommendations.

The evaluation results are exported to:

```text
recommendations/reports/
│
├── evaluation_metrics.csv
├── evaluation_metrics.md
├── evaluation_metrics.png
└── weight_search.csv
```

These reports provide quantitative insights into recommendation quality, catalog coverage, diversity, and prediction performance.

## 🧪 Testing

Run the recommendation and place application tests using:

```bash
python manage.py test recommendations places
```

## 🔮 Future Improvements

- Advanced recommendation personalization.
- Deep Learning-based recommendation models.
- Real-time recommendation updates.
- Improved recommendation explainability.
- Advanced geospatial search.
- A/B testing for recommendation strategies.
- Enhanced recommendation performance monitoring.
- Production deployment and scalability improvements.

## 👩‍💻 Author

**Developed as a Full-Stack Development and Data Science Project.**

Core areas: Django | Python | Machine Learning | Hybrid Recommendation Systems | Data Analysis

