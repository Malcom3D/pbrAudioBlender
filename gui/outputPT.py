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
from bpy.types import Panel, UIList
from bpy.types import RENDER_MT_framerate_presets

classes = []

class PBRAUDIO_PT_format_panel(Panel):
    """Panel for pbrAudio Format settings"""
    bl_label = "Format"
    bl_idname = "PBRAUDIO_PT_format_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"

    @classmethod
    def poll(cls, context):
        return context.scene.render.engine == 'PBRAUDIO'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        scene = context.scene

        layout.prop(scene.pbraudio, "audio_quality")
        col = layout.column(align=True)
        col.prop(scene.pbraudio, "sample_rate", text="Sample Rate")
        layout.prop(scene.pbraudio, "bit_depth")

classes.append(PBRAUDIO_PT_format_panel)

class PBRAUDIO_PT_output_panel(Panel):
    """Panel for pbrAudio Format settings"""
    bl_label = "Output"
    bl_idname = "PBRAUDIO_PT_output_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"

    @classmethod
    def poll(cls, context):
        return context.scene.render.engine == 'PBRAUDIO'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        scene = context.scene

        layout.prop(scene.pbraudio, "output_format")
        if scene.pbraudio.output_format == 'SURROUND':
            layout.prop(scene.pbraudio, "surround_format")
            layout.prop(scene.pbraudio, "enable_vog")
        elif scene.pbraudio.output_format == 'STEREO':
            layout.prop(scene.pbraudio, "stereo_format")
            if scene.pbraudio.stereo_format == 'HRTF':
                layout.prop(scene.pbraudio, "hrtf_file")
        layout.prop(scene.pbraudio, "file_format")
        layout.prop(scene.pbraudio, "output_path")

classes.append(PBRAUDIO_PT_output_panel)

class PBRAUDIO_PT_frame_range_panel(Panel):
    """Panel for pbrAudio Frame Range settings"""
    bl_label = "Frame Range"
    bl_idname = "PBRAUDIO_PT_frame_range_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"

    @classmethod
    def poll(cls, context):
        return context.scene.render.engine == 'PBRAUDIO'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        scene = context.scene

        col = layout.column(align=True)
        col.enabled = True
        col.prop(scene, "frame_start", text="Frame Start")
        col.prop(scene, "frame_end", text="End")
        col.prop(scene.render, "fps", text="FPS")
        col.prop(scene.render, "fps_base", text="FPS BASE")

classes.append(PBRAUDIO_PT_frame_range_panel)

class PBRAUDIO_UL_blosc2_filters(UIList):
    """UIList for displaying blosc2 filters"""
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            layout.prop(item, "filter_type", text="")
        elif self.layout_type in {'GRID'}:
            layout.alignment = 'CENTER'
            layout.label(text="", icon='FILTER')
classes.append(PBRAUDIO_UL_blosc2_filters)

class PBRAUDIO_PT_storage_panel(Panel):
    """Panel for pbrAudio Storage settings"""
    bl_label = "Storage"
    bl_idname = "PBRAUDIO_PT_storage_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.render.engine == 'PBRAUDIO'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

classes.append(PBRAUDIO_PT_storage_panel)

class PBRAUDIO_PT_audio_storage_panel(Panel):
    """Panel for pbrAudio Storage settings"""
    bl_label = "AudioStorage"
    bl_idname = "PBRAUDIO_PT_audio_storage_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"
    bl_parent_id = "PBRAUDIO_PT_storage_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        scene = context.scene
        audio_storage = scene.pbraudiostorage

        layout.prop(audio_storage, "chunk_size_samples")
        layout.prop(audio_storage, "backend")
        layout.prop(audio_storage, "root_path")
        if audio_storage.backend == 'blosc2':
            layout.prop(audio_storage, "blosc2_codec")
            layout.prop(audio_storage, "blosc2_clevel")
            layout.prop(audio_storage, "blosc2_cparams_threads")
            layout.prop(audio_storage, "blosc2_dparams_threads")
            layout.label(text="Filters:")

            blosc2_filters = scene.pbraudiostorage_blosc2_filters
            blosc2_filters_index = scene.pbraudiostorage_blosc2_filters_index
            if len(blosc2_filters) == 0:
                blosc2_filters_index = -1
            elif blosc2_filters_index >= len(blosc2_filters):
                blosc2_filters_index = len(blosc2_filters) - 1
            elif blosc2_filters_index < 0:
                blosc2_filters_index = 0

            row = layout.row()
            row.template_list("PBRAUDIO_UL_blosc2_filters", "", scene, "pbraudiostorage_blosc2_filters", scene, "pbraudiostorage_blosc2_filters_index", rows=3)

            col = row.column(align=True)
            col.operator("pbraudiostorage.blosc2_filter_add", icon='ADD', text="")
            col.operator("pbraudiostorage.blosc2_filter_remove", icon='REMOVE', text="")
        elif audio_storage.backend == 'zarr':
            layout.prop(audio_storage, "zarr_store_kwargs")

classes.append(PBRAUDIO_PT_audio_storage_panel)

class PBRAUDIO_PT_klepto_storage_panel(Panel):
    bl_label = "Klepto EntityStore"
    bl_idname = "PBRAUDIO_PT_klepto_storage_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"
    bl_parent_id = "PBRAUDIO_PT_storage_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        scene = context.scene
        klepto_storage = scene.pbraudio_klepto_storage

        # Klepto Storage parameters
        layout.prop(klepto_storage, "klepto_path")
        layout.prop(klepto_storage, "klepto_archive_kind")
        layout.prop(klepto_storage, "klepto_cached")
        layout.prop(klepto_storage, "klepto_compress")
        layout.prop(klepto_storage, "klepto_use_numba_packing")
        if klepto_storage.klepto_use_numba_packing:
            layout.prop(klepto_storage, "klepto_numba_min_bytes")
        layout.prop(klepto_storage, "klepto_fsync")

classes.append(PBRAUDIO_PT_klepto_storage_panel)

class PBRAUDIO_PT_shared_storage_panel(Panel):
    bl_label = "Shared Text Storage"
    bl_idname = "PBRAUDIO_PT_shared_storage_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"
    bl_parent_id = "PBRAUDIO_PT_storage_panel"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.
    
        scene = context.scene
        shared_storage = scene.pbraudio_shared_storage

        # Shared Text Storage parameters
        layout.prop(shared_storage, "shared_path")

classes.append(PBRAUDIO_PT_shared_storage_panel)

class PBRAUDIO_PT_metadata_panel(Panel):
    """Panel for pbrAudio Frame Range settings"""
    bl_label = "Metadata"
    bl_idname = "PBRAUDIO_PT_metadata_panel"
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = "output"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.render.engine == 'PBRAUDIO'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False  # No animation.

        layout.label(text="Metadata Text")

classes.append(PBRAUDIO_PT_metadata_panel)
