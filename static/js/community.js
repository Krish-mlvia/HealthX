// Filter review cards based on the search input
document.addEventListener('DOMContentLoaded', function () {
    const searchInput = document.getElementById('searchInput');
    const reviewsContainer = document.getElementById('reviewsContainer');
    const reviewCards = reviewsContainer.getElementsByClassName('review-card');
  
    searchInput.addEventListener('input', function () {
      const filter = searchInput.value.toLowerCase();
      Array.from(reviewCards).forEach(function (card) {
        const hospitalName = card.getAttribute('data-hospital');
        if (hospitalName.includes(filter)) {
          card.style.display = '';
        } else {
          card.style.display = 'none';
        }
      });
    });
  
    // Handle the review form submission via AJAX (optional)
    const addReviewForm = document.getElementById('addReviewForm');
    addReviewForm.addEventListener('submit', function (e) {
      e.preventDefault();
      const formData = new FormData(addReviewForm);
      
      fetch('/add_review', {
        method: 'POST',
        body: formData
      })
      .then(response => response.json())
      .then(data => {
        if(data.success) {
          // Optionally, refresh the page or append the new review to the reviewsContainer
          alert(data.message);
          location.reload(); // for simplicity, reload to see the new review (if saved)
        } else {
          alert('Error adding review.');
        }
      })
      .catch(error => console.error('Error:', error));
    });
  });
  