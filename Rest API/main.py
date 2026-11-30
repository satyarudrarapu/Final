from flask import Flask, request, jsonify
import json
import os

app = Flask(__name__)

FILE_NAME = "employees.json"

def load_data():
    if not os.path.exists(FILE_NAME):
        return []

    with open(FILE_NAME, "r") as f:
        return json.load(f)


def save_data(data):
    with open(FILE_NAME, "w") as f:
        json.dump(data, f, indent=4)


@app.route("/")
def home():
    return "Employee REST API is Running"

@app.route("/employees", methods=["GET"])
def get_employees():
    employees = load_data()
    return jsonify(employees)

@app.route("/employees/<int:id>", methods=["GET"])
def get_employee(id):

    employees = load_data()

    for employee in employees:
        if employee["id"] == id:
            return jsonify(employee)

    return jsonify({"message": "Employee Not Found"}), 404

@app.route("/employees", methods=["POST"])
def add_employee():

    employees = load_data()

    new_employee = request.json

    if len(employees) == 0:
        new_employee["id"] = 1
    else:
        new_employee["id"] = employees[-1]["id"] + 1

    employees.append(new_employee)

    save_data(employees)

    return jsonify(
        {
            "message": "Employee Added Successfully",
            "employee": new_employee
        }
    ), 201

@app.route("/employees/<int:id>", methods=["PUT"])
def update_employee(id):

    employees = load_data()

    data = request.json

    for employee in employees:

        if employee["id"] == id:

            employee["name"] = data["name"]
            employee["department"] = data["department"]

            save_data(employees)

            return jsonify(
                {
                    "message": "Employee Updated Successfully",
                    "employee": employee
                }
            )

    return jsonify({"message": "Employee Not Found"}), 404

@app.route("/employees/<int:id>", methods=["DELETE"])
def delete_employee(id):

    employees = load_data()

    for employee in employees:

        if employee["id"] == id:

            employees.remove(employee)

            save_data(employees)

            return jsonify({"message": "Employee Deleted Successfully"})

    return jsonify({"message": "Employee Not Found"}), 404


if __name__ == "__main__":
    app.run(debug=True)