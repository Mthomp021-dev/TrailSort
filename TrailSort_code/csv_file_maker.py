import os
import csv
import shutil

csv_folder = "csv"
image_folder = "animal_images"

#when integrating, either redefine folder for clarity or put where the temporary location where the images are at.
os.makedirs(csv_folder, exist_ok=True) 
os.makedirs(image_folder, exist_ok=True)

#If you want to add towards animals sorted in future, add towards to the categories and then fix main: input/output below                                           
categories = ["Bear", "Deer", "Elk", "Mountain Lion", "Coyote"]

for category in categories:
    os.makedirs(
        os.path.join(image_folder, category),
        exist_ok=True
    )


def create_csv(data):
    number = 1

    while os.path.exists(
        os.path.join(csv_folder, f"{number}.csv")
    ):
        number += 1

    filename = os.path.join(csv_folder, f"{number}.csv")

    with open(filename, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Animal", "Image Name", "Image Path"])
        writer.writerows(data)

    print(f"Saved data to {filename}")


def add_animal():
    image_path = input("Enter animal image path: ").strip().strip('"')

    if not os.path.isfile(image_path):
        print("Image file not found!")
        return None

    image_name = os.path.basename(image_path)
    name = os.path.splitext(image_name)[0].lower()

   
    category = None

    for animal in categories:
        if animal.lower() in name:
            category = animal
            break

    if category is None:
        print("Filename must contain bear, deer, coyote, mountain lion, or elk.")
        return None


    category_folder = os.path.join(image_folder, category)
    destination = os.path.join(category_folder, image_name)

  
    base, extension = os.path.splitext(image_name)
    number = 1

    while os.path.exists(destination):
        destination = os.path.join(
            category_folder,
            f"{base}_{number}{extension}"
        )
        number += 1

    shutil.copy2(image_path, destination)

    print(f"{image_name} sorted into {category}!")

    return [category, os.path.basename(destination), destination]


def main():
    animal_data = []

    print("Sort your images, and save them!")

    while True:
        print("\n1. Add Animal Image")
        print("2. Save Animals to CSV")
        print("3. Exit")

        choice = input("Choose an option: ")

        if choice == "1":
            animal = add_animal()

            if animal is not None:
                animal_data.append(animal)

        elif choice == "2":
            if animal_data:
                create_csv(animal_data)
                animal_data.clear()
            else:
                print("No new animals to save!")

        elif choice == "3":
            if animal_data:
                create_csv(animal_data)
            break

        else:
            print("Invalid option!")


if __name__ == "__main__":
    main()
