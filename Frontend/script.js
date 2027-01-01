const API_URL = "http://127.0.0.1:5000/tasks";

const BASE_URL = "http://127.0.0.1:5000";

const authSection = document.getElementById("authSection");
const taskSection = document.getElementById("taskSection");

const registerForm = document.getElementById("registerForm");
const loginForm = document.getElementById("loginForm");
const logoutButton = document.getElementById("logoutButton");



const authMessage = document.getElementById("authMessage");
const welcomeMessage = document.getElementById("welcomeMessage");

const taskForm = document.getElementById("taskForm");
const tasksContainer = document.getElementById("tasksContainer");

const registerSection = document.querySelector(".register-section");
const loginSection = document.querySelector(".login-section");

const forgotSection = document.querySelector(".forgot-section");

const forgotPasswordButton = document.getElementById("forgotPasswordButton");
const backToLoginButton = document.getElementById("backToLoginButton");
const forgotPasswordForm = document.getElementById("forgotPasswordForm");

const showRegisterButton = document.getElementById("showRegisterButton");
const showLoginButton = document.getElementById("showLoginButton");


// Show the registration form
showRegisterButton.addEventListener("click", function() {
    loginSection.hidden = true;
    registerSection.hidden = false;
    authMessage.textContent = "";
});

// Show the login form
showLoginButton.addEventListener("click", function() {
    registerSection.hidden = true;
    loginSection.hidden = false;
    authMessage.textContent = "";
});

// Get tasks from the database
async function loadTasks() {
    try {
        const response = await fetch(API_URL, {
            credentials: "include"
        })

        if (!response.ok) {
    throw new Error("Please log in to view your tasks.");

}
        const tasks = await response.json();

        displayTasks(tasks);
    } catch (error) {
        console.error("Error loading tasks:", error);
    }
}

// Display tasks on the webpage
function displayTasks(tasks) {
    tasksContainer.innerHTML = "";

    if (tasks.length === 0) {
        tasksContainer.innerHTML = "<p>No tasks yet. Add your first task!</p>";
        return;
    }

    tasks.forEach(task => {
        const taskElement = document.createElement("div");
        taskElement.className = "task-item";

        taskElement.innerHTML = `
            <h3>${escapeHTML(task.title)}</h3>
            <p>Deadline: ${escapeHTML(task.deadline || "No deadline")}</p>
            <p>Status: ${task.completed ? "Completed" : "Pending"}</p>
        `;

        // Edit button
        const editButton = document.createElement("button");
        editButton.textContent = "Edit";

        editButton.addEventListener("click", () => {
            editTask(task.id, task.title, task.deadline);
        });

        // Complete or Undo button
        const completeButton = document.createElement("button");
        completeButton.textContent = task.completed ? "Undo" : "Complete";

        completeButton.addEventListener("click", () => {
            toggleTask(task.id, !task.completed);
        });


        // Delete button
        const deleteButton = document.createElement("button");
        deleteButton.textContent = "Delete";

        deleteButton.addEventListener("click", () => {
            deleteTask(task.id);
        });

        taskElement.appendChild(editButton);
        taskElement.appendChild(completeButton);
        taskElement.appendChild(deleteButton);

        tasksContainer.appendChild(taskElement);
    });
}

// Edit an existing task
async function editTask(taskId, currentTitle, currentDeadline) {

    const newTitle = prompt("Enter the new task title:", currentTitle);

    if (newTitle === null) {
        return;
    }

    const title = newTitle.trim();

    if (!title) {
        alert("Task title is required.");
        return;
    }

    const newDeadline = prompt(
        "Enter the new deadline (YYYY-MM-DD), or leave empty:",
        currentDeadline || ""
    );

    if (newDeadline === null) {
        return;
    }

    try {
        const response = await fetch(`${API_URL}/${taskId}`, {
            method: "PUT",
            credentials: "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                title: title,
                deadline: newDeadline.trim() || null
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Could not edit task.");
        }

        alert("Task updated successfully!");

        loadTasks();

    } catch (error) {
        console.error("Error editing task:", error);
        alert(error.message);
    }
}

// Safely display text entered by students
function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[character]);
}

// Add a new task
taskForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const title = document.getElementById("taskTitle").value.trim();
    const deadline = document.getElementById("taskDeadline").value;

    if (!title) {
        alert("Please enter a task title.");
        return;
    }

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            credentials : "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ title, deadline })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error ||"Could not add task.");
        }

        taskForm.reset();
        loadTasks();

    } catch (error) {
        console.error("Error adding task:", error);
        alert(error.message);
    }
});

// Complete or undo a task
async function toggleTask(taskId, completed) {
    try {
        const response = await fetch(`${API_URL}/${taskId}`, {
            method: "PATCH",
            credentials: "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ completed })
        });

        if (!response.ok) {
            throw new Error("Could not update task.");
        }

        loadTasks();

    } catch (error) {
        console.error("Error updating task:", error);
    }
}

// Delete a task
async function deleteTask(taskId) {
    if (!confirm("Are you sure you want to delete this task?")) {
        return;
    }

    try {
        const response = await fetch(`${API_URL}/${taskId}`, {
            method: "DELETE",
            credentials: "include"
        });

        if (!response.ok) {
            throw new Error("Could not delete task.");
        }

        loadTasks();

    } catch (error) {
        console.error("Error deleting task:", error);
    }
}


checkLogin();



registerForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const name = document.getElementById("registerName").value.trim();
    const email = document.getElementById("registerEmail").value.trim();
    const password = document.getElementById("registerPassword").value;
    const confirmPassword = document.getElementById("confirmPassword").value;

    // Check whether the passwords match
    if (password !== confirmPassword) {
        authMessage.textContent = "Passwords do not match. Please try again.";
        return;
    }

    try {
        const response = await fetch(`${BASE_URL}/register`, {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                name: name,
                email: email,
                password: password
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Registration failed.");
        }

        registerForm.reset();

        registerSection.hidden = true;
        loginSection.hidden = false;

        authMessage.textContent = "Account created successfully! Please log in.";

        document.getElementById("loginEmail").value = email;
        document.getElementById("loginPassword").focus();

    } catch (error) {
        authMessage.textContent = error.message;
    }
});



// Login an existing student
loginForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const email = document.getElementById("loginEmail").value.trim();
    const password = document.getElementById("loginPassword").value;

    try {
        const response = await fetch(`${BASE_URL}/login`, {
            method: "POST",
            credentials: "include",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                email: email,
                password: password
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Login failed.");
        }

        loginForm.reset();

        showTaskManager(result.user);

    } catch (error) {
        authMessage.textContent = error.message;
    }
});

// Show the task manager after successful login
function showTaskManager(user) {
    authSection.hidden = true;
    taskSection.hidden = false;

    welcomeMessage.textContent = `Welcome, ${user.name}!`;

    authMessage.textContent = "";

    loadTasks();
}


// Log out the current student
logoutButton.addEventListener("click", async function() {
    try {
        const response = await fetch(`${BASE_URL}/logout`, {
            method: "POST",
            credentials: "include"
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Logout failed.");
        }

        taskSection.hidden = true;
        authSection.hidden = false;

        welcomeMessage.textContent = "";
        tasksContainer.innerHTML = "<p>No tasks added yet.</p>";
        authMessage.textContent = "You have logged out successfully.";

    } catch (error) {
        alert(error.message);
    }
});


// Check whether a student is already logged in
async function checkLogin() {
    try {
        const response = await fetch(`${BASE_URL}/me`, {
            credentials: "include"
        });

        if (response.status === 401) {
            return;
        }

        if (!response.ok) {
            throw new Error("Could not check login status.");
        }

        const result = await response.json();

        showTaskManager(result.user);

    } catch (error) {
        console.error("Error checking login:", error);
        authMessage.textContent = "Unable to connect to the server. Please try again.";
    }
}


// Show or hide password
const passwordButtons = document.querySelectorAll(".toggle-password");

passwordButtons.forEach(function(button) {

    button.addEventListener("click", function() {

        const targetId = button.dataset.target;
        const passwordInput = document.getElementById(targetId);

        if (passwordInput.type === "password") {
            passwordInput.type = "text";
            button.textContent = "Hide";
        } else {
            passwordInput.type = "password";
            button.textContent = "Show";
        }

    });

});

// Open Forgot Password screen
forgotPasswordButton.addEventListener("click", function() {

    loginSection.hidden = true;
    registerSection.hidden = true;
    forgotSection.hidden = false;

    authMessage.textContent = "";

});

// Return to Login screen
backToLoginButton.addEventListener("click", function() {

    forgotSection.hidden = true;
    loginSection.hidden = false;

    authMessage.textContent = "";

});

// Request a password reset
forgotPasswordForm.addEventListener("submit", async function(event) {

    event.preventDefault();

    const email = document.getElementById("forgotEmail").value.trim();

    try {
        const response = await fetch(`${BASE_URL}/forgot-password`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                email: email
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || "Something went wrong.");
        }

        authMessage.textContent = result.message;

        forgotPasswordForm.reset();

    } catch (error) {
        authMessage.textContent = error.message;
    }

});


