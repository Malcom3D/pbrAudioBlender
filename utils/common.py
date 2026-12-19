# Copyright (C) 2025 Malcom3D <malcom3d.gpl@gmail.com>
#
# This file is part of pbrAudio.
#
# pbrAudio is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# pbrAudio is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with pbrAudio.  If not, see <https://www.gnu.org/licenses/>.
# SPDX-License-Identifier: GPL-3.0-or-later

import bpy
import math
import json
import hashlib
import mathutils
from bpy.types import Operator
from bpy.props import FloatProperty, IntProperty, StringProperty, EnumProperty
from bpy_extras.object_utils import AddObjectHelper

from ..utils import environment_json
from ..exporter.collision_exporter import CollisionExporter

classes = []

def get_acoustic_domain_bounds():
    """Get the bounding box of the acoustic domain"""
    for world in bpy.data.worlds:
        if hasattr(world, 'pbraudio') and hasattr(world.pbraudio, 'acoustic_domain'):
            domain = world.pbraudio.acoustic_domain
            if domain:
                # Get world matrix
                matrix = domain.matrix_world 
                
                # Get bounding box corners in world space
                corners = [matrix @ mathutils.Vector(corner) for corner in domain.bound_box]
                
                # Calculate min and max
                min_co = mathutils.Vector((
                    min(c.x for c in corners),
                    min(c.y for c in corners),
                    min(c.z for c in corners)
                ))
                max_co = mathutils.Vector((
                    max(c.x for c in corners),
                    max(c.y for c in corners),
                    max(c.z for c in corners)
                ))

                return min_co, max_co

    return None, None

def is_point_inside_domain(point):
    """Check if a point is inside the acoustic domain"""
    min_co, max_co = get_acoustic_domain_bounds()
    if min_co is None or max_co is None:
        return True  # No domain defined, allow placement anywhere

    return (min_co.x <= point.x <= max_co.x and
            min_co.y <= point.y <= max_co.y and
            min_co.z <= point.z <= max_co.z)

def fibonacci_sphere(num_points):
    """
    Generate uniformly distributed points on a sphere using Fibonacci spiral.
    Returns list of (x, y, z) coordinates on unit sphere.
    """
    points = []
    phi = math.pi * (3.0 - math.sqrt(5.0))  # golden angle in radians
    
    for i in range(num_points):
        y = 1 - (i / float(num_points - 1)) * 2  # y goes from 1 to -1
        radius = math.sqrt(1 - y * y)  # radius at y
        
        theta = phi * i  # golden angle increment
        
        x = math.cos(theta) * radius
        z = math.sin(theta) * radius
        
        points.append((x, y, z))
    
    return points

def create_boundary_empties(center_obj, num_channels, radius):
    """Create boundary empties around the center object"""
    bpy.ops.object.select_all(action='DESELECT')
    boundary_empties = []

    # Generate uniformly distributed points on sphere
    sphere_points = fibonacci_sphere(num_channels)
    
    for i, (x, y, z) in enumerate(sphere_points):
        # Calculate position relative to center
        position = center_obj.location + mathutils.Vector((x, y, z)) * radius

        # Create boundary empty
        boundary_empty = bpy.data.objects.new(f"WorldEnvironment_{i:02d}", None)
        boundary_empty.empty_display_type = 'PLAIN_AXES'
        boundary_empty.empty_display_size = 0.05
        boundary_empty.location = position

        # Add pbraudio properties
        scene = bpy.context.scene
        if hasattr(scene, 'pbraudio') and scene.pbraudio.cache_path:
            cache_path = scene.pbraudio.cache_path
            if cache_path.startswith('//'):
                cache_path = bpy.path.abspath(cache_path)
            boundary_empty.pbraudio.source = True
            boundary_empty.pbraudio.source_type = 'SPHERE'
            boundary_empty.pbraudio.source_sphere_size = 0
            boundary_empty.pbraudio.environment_boundary = True
            boundary_empty.pbraudio.source_file = f"{cache_path}/Environments/{center_obj.name}/{boundary_empty.name}.raw"

        # Make non-selectable
        boundary_empty.hide_select = True

        # Link to collection
        bpy.context.collection.objects.link(boundary_empty)

        # Parent to center empty
        boundary_empty.parent = center_obj

        # Store reference
        boundary_empties.append(boundary_empty)

    return boundary_empties

def update_boundary_count(center_obj, new_channel_count):
    """Update the number of boundary empties based on channel count"""
    radius = center_obj.pbraudio.environment_size
    # Get current boundaries
    current_boundaries = []
    if "pbraudio_boundary_empties" in center_obj:
        boundary_names = center_obj["pbraudio_boundary_empties"]
        for name in boundary_names:
            boundary_obj = bpy.data.objects.get(name)
            if boundary_obj:
                current_boundaries.append(boundary_obj)

    current_count = len(current_boundaries)

    if new_channel_count == current_count:
        return  # No change needed

    # Remove excess boundaries
    if new_channel_count < current_count:
        for i in range(new_channel_count, current_count):
            if i < len(current_boundaries):
                bpy.data.objects.remove(current_boundaries[i], do_unlink=True)

    # Add new boundaries if needed
    elif new_channel_count > current_count:
        # Generate new sphere points for all channels
        sphere_points = fibonacci_sphere(new_channel_count)
        
        for i in range(current_count, new_channel_count):
            x, y, z = sphere_points[i]
            
            # Calculate position relative to center
            position = center_obj.location + mathutils.Vector((x, y, z)) * radius

            # Create new boundary empty
            boundary_empty = bpy.data.objects.new(f"WorldEnvironment_{i:02d}", None)
            boundary_empty.empty_display_type = 'PLAIN_AXES'
            boundary_empty.empty_display_size = 0.05
            boundary_empty.location = position
            boundary_empty.parent = center_obj
            boundary_empty.hide_select = True

            # Link to collection
            bpy.context.collection.objects.link(boundary_empty)

            current_boundaries.append(boundary_empty)

    # Update the stored boundary names
    center_obj["pbraudio_boundary_empties"] = [obj.name for obj in current_boundaries[:new_channel_count]]

    # Update positions for all boundaries
    update_boundary_positions(center_obj, current_boundaries[:new_channel_count], radius)

def update_boundary_positions(center_obj, boundary_empties, radius):
    """Update boundary positions based on center object location and domain constraints"""
    min_co, max_co = get_acoustic_domain_bounds()
    print('get_acoustic_domain_bounds: ', min_co, max_co)

    # Generate sphere points for all boundaries
    sphere_points = fibonacci_sphere(len(boundary_empties))
    
    for i, boundary in enumerate(boundary_empties):
        x, y, z = sphere_points[i]

        # Calculate LOCAL position (relative to parent)
        local_position = mathutils.Vector((x, y, z)) * radius

        # If we need to constrain to domain, we should update the world position
        # and then convert back to local
        if min_co is not None and max_co is not None:
            # Calculate world position
            world_position = center_obj.matrix_world @ local_position

            # Check if inside domain
            if not is_point_inside_domain(world_position):
                print('is_point_inside_domain')
                # Find intersection with domain along the radial direction

                direction = (world_position - center_obj.location).normalized()

                # Test multiple distances to find maximum allowed
                max_allowed_radius = radius
                for test_radius in range(int(radius * 100), 0, -1):
                    test_position = center_obj.location + direction * (test_radius / 100.0)
                    if is_point_inside_domain(test_position):
                        max_allowed_radius = test_radius / 100.0
                        break

                # Calculate new local position
                new_local_position = direction * max_allowed_radius
                boundary.location = new_local_position

def remove_key(d, target):
    """Recursively remove a key from a nested dictionary"""
    for key in list(d):  # Copy keys so deletion is safe
        if key == target:
            del d[key]
        elif isinstance(d[key], dict):
            remove_key(d[key], target)

def compute_object_hash(context, obj):
    """Compute a unique hash of the object"""
    scene = context.scene
    hash_input = []

    # Include object name
    hash_input.append(obj.name)

    # Include relative object shape geometry
    current_frame = scene.frame_current
    scene.frame_set(1)
    # Get evaluated object (for modifiers and animation)
    depsgraph = context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()

    verts_local = np.zeros((len(mesh.vertices), 3), dtype=np.float32)
    for i, vert in enumerate(mesh.vertices):
        co = vert.co
        verts_local[i] = [co.x, co.y, co.z]

    eval_obj.to_mesh_clear()
    scene.frame_set(current_frame)

    hash_input.append(verts_local.tolist())

    # Include acoustic shader
    acoustic_shader = CollisionExporter(scene).get_acoustic_properties_from_material(obj)
    # remove collision specific properties from acoustic shader
    remove_key(acoustic_shader, "failure_stress")
    hash_input.append(acoustic_shader)

    # Include pbrAudio properties that affect hash
    hash_input.append(str(obj.pbraudio.ground))
    hash_input.append(str(obj.pbraudio.proxy))
    hash_input.append(str(obj.pbraudio.proxy_type))
    hash_input.append(str(obj.pbraudio.resonance_modes))

    # Create hash
    hash_str = json.dumps(hash_input, sort_keys=True)
    return hashlib.sha256(hash_str.encode()).hexdigest()

def compute_collision_hash(context):
    """Compute a hash of the collision collection state"""
    scene = context.scene
    if not scene.pbraudio.collision_collection:
        return ""

    hash_input = []

    # Include collection name
    hash_input.append(scene.pbraudio.collision_collection.name_full)

    # Include all object names and their properties
    for obj in scene.pbraudio.collision_collection.objects:
        hash_input.append(obj.name)
        hash_input.append(str(obj.type))
        obj.pbraudio.hash = compute_object_hash(context, obj)

        # Include pbrAudio properties that affect cache
        if hasattr(obj, 'pbraudio'):
            hash_input.append(str(obj.pbraudio.stochastic_variation))
            hash_input.append(str(obj.pbraudio.ground))
            hash_input.append(str(obj.pbraudio.resonance))
            hash_input.append(str(obj.pbraudio.resonance_modes))
            hash_input.append(str(obj.pbraudio.connected))
            hash_input.append(str(obj.pbraudio.fractured))
            hash_input.append(str(obj.pbraudio.proxy))
            hash_input.append(str(obj.pbraudio.proxy_type))
            hash_input.append(str(obj.pbraudio.hash))

    # Include scene animation range
    hash_input.append(scene.pbraudio.modal_modes)
    hash_input.append(scene.pbraudio.enable_audio_forces_postprocess)
    hash_input.append(scene.pbraudio.enable_synth_postprocess)

    # Create hash
    hash_str = json.dumps(hash_input, sort_keys=True)
    return hashlib.sha256(hash_str.encode()).hexdigest()
